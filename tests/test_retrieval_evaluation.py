"""Regression checks for the evaluation itself, independent of scoring heuristics."""

import importlib.util
import math
from pathlib import Path

import pytest

from chronicle.memory_service import MemoryService
from chronicle.retrieval import service_context
from chronicle.store import Store


@pytest.fixture(scope="module")
def probe():
    path = Path(__file__).parents[1] / "scripts" / "retrieval_evaluation.py"
    spec = importlib.util.spec_from_file_location("evaluation", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def service(tmp_path_factory, probe):
    db = tmp_path_factory.mktemp("evaluation") / "evaluation.db"
    service = MemoryService(Store(db))
    probe.populate(service)
    return service


def test_grades_denominators_and_duplicate_hits(probe):
    grades = {"primary": 2, "secondary": 1}
    score = probe.metrics(["secondary", "secondary", "primary"], grades)
    assert score["top1"] == 0
    assert score["recall@1"] == 0.5
    assert score["recall@3"] == 1
    assert score["precision@3"] == pytest.approx(2 / 3)
    assert score["mrr@5"] == 1
    assert score["ndcg@5"] == pytest.approx((1 + 3 / 2) / (3 + 1 / math.log2(3)))
    assert probe.metrics(["x"] * 5 + ["primary"], grades)["mrr@5"] == 0
    assert probe.metrics([], {}) == {"abstained": 1}
    assert probe.metrics(["x"], {}) == {"abstained": 0}


def test_full_corpus(probe, service):
    result = probe.evaluate(service, 2)
    assert result["samples"] == 72
    assert result["answerable"] == 30 and result["unanswerable"] == 6
    assert {row["language"] for row in result["details"]} == {"en", "ru", "mixed"}
    assert result["authorization_denials"] == 3
    assert result["audited_items"] >= result["supported_claims"] > 0
    assert result["current_sources"] == 40
    assert result["quality"]["top1"] >= 0.7
    assert result["excluded_sources"] == 6
    cases = {row["case"]: row for row in result["details"]}
    for kind in ("cancelled", "retracted", "foreign"):
        assert not cases[kind]["top5"]
    assert set(cases["conflict"]["top5"]) == {"udp", "tcp"}


@pytest.mark.parametrize(
    ("mutation", "reason"),
    [
        ({"sources": []}, "unsupported citation"),
        ({"sources": ["foreign-event"]}, "unsupported citation"),
        ({"source": "shadow-1"}, "unknown or foreign source"),
        ({"source": "codec-v1"}, "obsolete source"),
        ({"revision": 7}, "mismatched revision"),
        ({"provenance": "observed"}, "unsupported provenance"),
        ({"text": "fabricated"}, "unsupported excerpt"),
        ({"text": "…"}, "unsupported excerpt"),
        ({"text": "Background."}, "unsupported excerpt"),
        ({"text": "Background. " * 41 + "…"}, "unsupported excerpt"),
        ({"title": "Fabricated runner incident"}, "unsupported excerpt"),
        ({"title": "Runner incident…"}, "unsupported excerpt"),
    ],
)
def test_injected_corruption_fails_audit(probe, service, mutation, reason):
    packet = service_context(service, probe.grant("atlas"), "atlas", task="watchdog")
    entries = {r["body"]["record_id"]: r["body"] for r in service.ledger.rows(["atlas"])}
    probe.verify(packet, "atlas", entries)
    hit = next(i for i in packet["items"] if i["source"] == "tail")
    assert hit["text"].endswith("…") and "watchdog" not in hit["text"]
    assert "watchdog" in entries["tail"]["text"]
    hit.update(mutation)
    with pytest.raises(ValueError, match=reason):
        probe.verify(packet, "atlas", entries)


@pytest.mark.parametrize(
    ("pid", "mutation"),
    [
        ("atlas", {"text": "three fabricated reason"}),
        ("atlas", {"title": "Incorrect quorum"}),
        ("disputed", {"text": "tcp — fabricated rationale"}),
        ("disputed", {"title": "ADR-13"}),
    ],
)
def test_injected_decision_fails_audit(probe, service, pid, mutation):
    packet = service_context(service, probe.grant(pid), pid, task="quorum transport")
    if pid == "atlas":
        entries = {r["body"]["record_id"]: r["body"] for r in service.ledger.rows([pid])}
        hit = next(i for i in packet["items"] if i["source"] == "accepted")
    else:
        entries = {e["event_id"]: e for e in service.store.events(pid)}
        hit = next(i for i in packet["items"] if i["kind"] == "decision" and i["source"] == "tcp")
    probe.verify(packet, pid, entries)
    hit.update(mutation)
    with pytest.raises(ValueError, match="decision|local choice|excerpt"):
        probe.verify(packet, pid, entries)
