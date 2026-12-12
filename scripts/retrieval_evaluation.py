"""Frozen synthetic engineering-v1 evaluation. No model, network or real agent data."""

import argparse
import datetime as dt
import hashlib
import json
import math
import statistics
import tempfile
import time
import tracemalloc
from pathlib import Path

from chronicle.events import MEMORY_FIELDS, normalize
from chronicle.memory_service import ApiFault, MemoryService, evidence, record_base
from chronicle.retrieval import encode, service_context
from chronicle.store import Store

FIXTURE = Path(__file__).resolve().parents[1] / "docs" / "retrieval_cases.json"
CLOCK = dt.datetime(2026, 6, 1, tzinfo=dt.UTC)
RETIRED = {"codec-v1", "ice", "thaw", "old", "trial", "cancel"}
EXPERIMENT = json.loads(FIXTURE.read_bytes())


def grant(project, *scopes):
    return dict(
        principal_id="reader",
        agent_id="reader",
        allow_content=True,
        projects=[project],
        scopes=list(scopes) or ["read"],
    )


def populate(service):
    def write(operation, item):
        service.execute(
            operation,
            {"record": item, "idempotency_key": item["record_id"]},
            grant(item["project_id"], "write", "decide"),
        )

    def base(key, pid="atlas", **extra):
        return dict(
            record_base(key, pid, key, "2026-03-01T10:00:00Z", "reader", "unit", "agent_reported"),
            **extra,
        )

    def event(pid, eid, notes, summary="Synthetic fixture"):
        body = base(
            eid,
            pid,
            event_id=eid,
            event_type="note",
            status="completed",
            category="experiment",
            summary=summary,
            knowledge=notes,
            test_results=[],
        )
        if eid in {"e0", "foreign-event"}:
            body["project_context"] = base(
                pid + "-info",
                pid,
                name="Atlas",
                description="Lab",
                current_goal="",
                implemented=[],
                open_questions=[],
                llm_summary="",
                source_ids=[eid],
            )
        write("append_event", body)

    def note(pid, eid, key, title, text, **extra):
        if key in {"tail", "body"}:
            text = "Background. " * 920 + text
        return base(
            key,
            pid,
            knowledge_id=key,
            category="implementation",
            title=title,
            text=text,
            source_event_ids=[eid],
            **extra,
        )

    notes = EXPERIMENT["notes"]
    for i in range(0, len(notes), 8):
        eid = f"e{i}"
        event("atlas", eid, [note("atlas", eid, *n) for n in notes[i : i + 8]])
    event(
        "shadow",
        "foreign-event",
        [
            note("shadow", "foreign-event", "shadow-1", "Artifact cache eviction", "canaryzeta"),
        ],
    )

    # Different authored times deliberately oppose the ledger's revision order.
    def revise(item, key, **extra):
        return dict(
            item,
            record_id=key,
            request_id=key,
            revision=2,
            supersedes=item["record_id"],
            timestamp="2026-02-01T00:00:00Z",
            **extra,
        )

    old_notes, new_notes = [], []
    for first, last, title, status in (
        ("codec-v1", "codec-v2", "Compression dictionary", "active"),
        ("ice", "thaw", "Borealis", "retracted"),
    ):
        initial = note("atlas", "revisions", first, title, "Use revision one.")
        revised = revise(initial, last, status=status, text="Use revision two.")
        # Each immutable parent contains the cited revision.
        revised["source_event_ids"] = ["updates"]
        old_notes.append(initial)
        new_notes.append(revised)
    event("atlas", "revisions", old_notes)
    event("atlas", "updates", new_notes)

    event("atlas", "votes", [], "Initial vote required one copy.")
    event("atlas", "revision-vote", [], "Final vote required three copies for consistency.")
    for first, last, key, title, status in (
        ("old", "accepted", "ADR-71", "ADR-71 Replica quorum / реплики", "Accepted"),
        ("trial", "cancel", "ADR-99", "Nightjar", "Rejected"),
    ):
        decision = base(
            first,
            decision_id=key,
            title=title,
            category="architecture",
            problem="Consistency",
            alternatives=["one", "three"],
            choice="one",
            rationale="Availability",
            consequences=["Less redundancy"],
            source_event_ids=["votes"],
            evidence=[evidence("atlas", "votes")],
            status="Accepted",
        )
        write("register_decision", decision)
        write(
            "register_decision",
            revise(
                decision,
                last,
                choice="three",
                status=status,
                source_event_ids=["revision-vote"],
                evidence=[evidence("atlas", "revision-vote")],
            ),
        )

    # Concurrent local reports can disagree. A separate project keeps these warnings
    # from occupying two unconditional slots in every unrelated query.
    for source in ("udp", "tcp"):
        report = {key: [] for key in MEMORY_FIELDS}
        report.update(
            Task="Review",
            Confidence="Provisional",
            Decisions=[
                dict(
                    id="ADR-92",
                    status="Accepted",
                    choice=source,
                    problem="Transport",
                    rationale="Transport selection",
                    alternatives=["udp", "tcp"],
                    consequences="Review",
                )
            ],
        )
        item = normalize(
            {"hook_event_name": "SessionStart", "session_id": source}, {"computer_id": "lab"}
        )
        item.update(
            event_id=source,
            kind="MemoryReport",
            occurred_at=CLOCK.isoformat(),
            evidence="agent_reported",
            payload={"report": report},
            project_id="disputed",
            worktree_id="local",
            project={"name": "Disputed", "remote": ""},
        )
        service.store.append([item])


def metrics(ids, gold):
    """Use the first occurrence of each source. A duplicate still occupies a rank."""
    values = [gold.get(k, 0) if k not in ids[:i] else 0 for i, k in enumerate(ids[:5])]
    if not gold:
        return {"abstained": int(not ids)}

    def dcg(grades):
        return sum((2**grade - 1) / math.log2(i + 2) for i, grade in enumerate(grades))

    return {
        "top1": int(bool(values) and values[0] == max(gold.values())),
        **{f"recall@{k}": sum(v > 0 for v in values[:k]) / len(gold) for k in (1, 3, 5)},
        "precision@3": sum(v > 0 for v in values[:3]) / 3,
        "mrr@5": next((1 / (i + 1) for i, v in enumerate(values) if v), 0),
        "ndcg@5": dcg(values) / dcg(sorted(gold.values(), reverse=True)[:5]),
    }


def check_excerpt(item, title, text):
    for field, expected, limit in (("title", title, 160), ("text", text, 480)):
        shown = item[field]
        if shown == expected and len(expected) <= limit:
            continue
        if not (
            isinstance(shown, str)
            and shown.endswith("…")
            and 0 < len(shown) - 1 <= limit
            and len(shown) - 1 < len(expected)
            and expected.startswith(shown[:-1])
        ):
            raise ValueError("unsupported excerpt")


def verify(packet, pid, records):
    """Check all items including fallback, not just relevant hits."""
    if packet["project_id"] != pid or "canaryzeta" in encode(packet):
        raise ValueError("foreign project")
    supported = 0
    for item in packet["items"]:
        key = item["source"]
        if key not in records:
            raise ValueError("unknown or foreign source")
        if key in RETIRED:
            raise ValueError("obsolete source")
        original = records[key]
        if original["project_id"] != pid:
            raise ValueError("foreign project")
        if item["provenance"] != "agent_reported":
            raise ValueError("unsupported provenance")
        if item["channel"] == "local":
            if original.get("kind") != "MemoryReport":
                raise ValueError("incorrect local reference")
            if item["kind"] == "decision":
                decision = original["payload"]["report"]["Decisions"][0]
                if (
                    item["decision_id"] != decision["id"]
                    or item["status"] != decision["status"]
                    or item["title"] != decision["id"]
                    or item["text"] != decision["choice"] + " — " + decision["rationale"]
                ):
                    raise ValueError("unsupported local choice")
                supported += 1
            continue
        links = original.get("source_event_ids", original.get("source_ids", []))
        if links != item["sources"] or any(
            records.get(link, {}).get("event_id") != link for link in links
        ):
            raise ValueError("unsupported citation")
        if item["kind"] == "KnowledgeRecord":
            if not links or original not in records[links[0]]["knowledge"]:
                raise ValueError("missing primary knowledge record")
            check_excerpt(item, original["title"], original["text"])
            supported += 1
        if item["kind"] == "DecisionRecord":
            if (
                not links
                or original["choice"] not in records[links[0]]["summary"]
                or item["decision_id"] != original["decision_id"]
            ):
                raise ValueError("missing primary decision evidence")
            text = " ".join(original[key] for key in ("choice", "rationale", "problem"))
            check_excerpt(item, original["title"], text)
            supported += 1
        for field in ("status", "revision", "supersedes", "timestamp"):
            if item[field] != original[field]:
                raise ValueError("mismatched revision")
    return supported


def check_access(service):
    denied = 0
    for pid, actor, status in (
        ("shadow", grant("atlas"), 404),
        ("atlas", grant("shadow"), 404),
        ("atlas", grant("atlas", "write"), 403),
    ):
        try:
            service_context(service, actor, pid, task="canaryzeta")
        except ApiFault as exc:
            if exc.status == status:
                denied += 1
                continue
        raise ValueError("unexpected project authorization")
    return denied


def evaluate(service, repeats):
    denied = check_access(service)
    catalogs = {
        "atlas": {r["body"]["record_id"]: r["body"] for r in service.ledger.rows(["atlas"])},
        "disputed": {e["event_id"]: e for e in service.store.events("disputed")},
    }
    # Even a reader allowed to see both Atlas projects must get just one here.
    both = dict(grant("atlas"), projects=["atlas", "shadow"])
    complete = service_context(service, both, "atlas", clock=CLOCK, budget_bytes=65536)
    verify(complete, "atlas", catalogs["atlas"])
    expected = {
        key
        for key, record in catalogs["atlas"].items()
        if record.get("event_type") != "register_decision"
    } - RETIRED
    if complete["omitted"] or {i["source"] for i in complete["items"]} != expected:
        raise ValueError("unexpected full projection")
    details, times, cpu, checked, claims = [], [], 0.0, 0, 0
    for language, case, query, gold in EXPERIMENT["queries"]:
        pid = "disputed" if case == "conflict" else "atlas"
        if set(gold) - catalogs[pid].keys() or set(gold) & RETIRED:
            raise ValueError("invalid relevance label")
        actor = grant(pid)
        first = None
        for _ in range(repeats):
            start_cpu = time.process_time()
            start = time.perf_counter()
            packet = service_context(service, actor, pid, task=query, clock=CLOCK)
            times.append((time.perf_counter() - start) * 1000)
            cpu += time.process_time() - start_cpu
            if first is not None and packet != first:
                raise ValueError("non-repeatable ranking")
            first = packet
        claims += verify(packet, pid, catalogs[pid])
        checked += len(packet["items"])
        if case == "conflict" and {
            i["source"] for i in packet["items"] if i.get("conflicting_choice")
        } != set(gold):
            raise ValueError("missing conflicting decision")
        matches = [i["source"] for i in packet["items"] if i["matched"]]
        details.append(
            dict(
                language=language,
                case=case,
                query=query,
                top5=matches[:5],
                metrics=metrics(matches, gold),
            )
        )

    def mean(rows):
        return {key: round(statistics.mean(row[key] for row in rows), 4) for key in rows[0]}

    positive = [d["metrics"] for d in details if "top1" in d["metrics"]]
    negative = [d["metrics"] for d in details if "abstained" in d["metrics"]]
    # Profile allocations separately to leave uninstrumented timing intact.
    peak = None
    if not tracemalloc.is_tracing():
        tracemalloc.start()
        try:
            for d in details:
                pid = "disputed" if d["case"] == "conflict" else "atlas"
                service_context(service, grant(pid), pid, task=d["query"], clock=CLOCK)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
    return dict(
        dataset=EXPERIMENT["version"],
        fixture_sha256=hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
        answerable=len(positive),
        unanswerable=len(negative),
        quality=mean(positive),
        negatives=mean(negative),
        audited_items=checked,
        current_sources=len(expected),
        excluded_sources=len(RETIRED),
        authorization_denials=denied,
        supported_claims=claims,
        samples=len(times),
        cpu_ms=round(cpu * 1000, 3),
        peak_python_bytes=peak,
        p50_ms=round(statistics.median(times), 3),
        p95_ms=round(sorted(times)[math.ceil(len(times) * 0.95) - 1], 3),
        details=details,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("repeats must be positive")
    with tempfile.TemporaryDirectory() as directory:
        server = MemoryService(Store(Path(directory) / "engineering.db"))
        populate(server)
        print(json.dumps(evaluate(server, args.repeats), indent=2))
