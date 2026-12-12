"""Black-box Chronicle changes stream and ecosystem producer conventions."""

import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

import httpx
import jsonschema
import pytest
from conftest import serve
from fip_helpers import artifact, decision, event, grant, knowledge, revision
from fip_helpers import test_result as result_record

from chronicle.collector import create_app
from chronicle.contracts import validate
from chronicle.memory_service import evidence

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "chronicle_reader.py"
read_page = runpy.run_path(str(SCRIPT))["read_page"]
PROJECT = "game-one"
CHANGES = "/v1/memory/changes"


def auth(token):
    return {"Authorization": "Bearer " + token}


def write(client, collection, record):
    response = client.post(
        "/v1/memory/" + collection,
        json=record,
        headers={**auth("agent-a"), "Idempotency-Key": record["record_id"]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["record_id"] == record["record_id"]
    return response.json()


@pytest.fixture
def stream(tmp_path):
    reader = grant("mirror", "mirror", ["read"])
    grants = [
        grant(projects=[PROJECT, "other"]),
        reader,
        grant("writer", "writer", ["write"]),
        grant("peer", "peer", ["read"], [PROJECT, "other"]),
        {**grant("limited", "limited", ["read"]), "allow_content": False},
    ]
    app = create_app(tmp_path / "test.sqlite", grants)
    with serve(app) as url, httpx.Client(base_url=url, trust_env=False) as client:
        yield client, url, reader


def test_independent_changes_reader_and_revision_replay(stream):
    client, url, reader = stream
    assert read_page(url, "mirror", PROJECT)["next_cursor"] is None
    first = event()
    item = knowledge(first["record_id"])
    first["knowledge"] = [item]
    write(client, "events", first)
    write(client, "events", event(pid="other", summary="another-project-only"))
    # Separate isolated Python interpreter, no installed Chronicle imports.
    code = """
import json,runpy,sys
read_page=runpy.run_path(sys.argv[1])["read_page"]
assert "chronicle" not in sys.modules
print(json.dumps(read_page(sys.argv[2], "mirror", "game-one", limit=1)))
"""
    page = json.loads(
        subprocess.check_output([sys.executable, "-I", "-S", "-c", code, str(SCRIPT), url])
    )
    assert page["has_more"] and page["items"][0]["record"] == first
    updated = revision(item)
    updated["status"] = "retracted"
    ack = write(client, "knowledge", updated)
    assert write(client, "knowledge", updated) == ack
    # Append while the reader is between pages. Source clocks are not cursors.
    old = event()
    old["timestamp"] = "2001-01-01T00:00:00Z"
    write(client, "events", old)
    seen = []
    for _ in range(10):
        for row in page["items"]:
            validate(row["record_type"], row["record"])
            seen.append(row["record"])
        if not page["has_more"]:
            break
        page = read_page(url, "mirror", PROJECT, page["next_cursor"], 1)
    assert len({r["record_id"] for r in seen}) == len(seen) == 5
    assert seen[1] == item and seen[3] == updated and seen[4] == old
    assert seen[2]["event_type"] == "register_knowledge"
    cursor = page["next_cursor"]
    empty = read_page(url, "mirror", PROJECT, cursor)
    assert empty["items"] == [] and empty["next_cursor"] == cursor
    latest = event()
    write(client, "events", latest)
    assert read_page(url, "mirror", PROJECT, cursor)["items"][0]["record"] == latest
    reader["revoked"] = True
    with pytest.raises(RuntimeError, match="401"):
        read_page(url, "mirror", PROJECT, cursor)


def test_changes_access_and_malformed_requests(stream):
    client, url, reader = stream
    secret = event(summary="private-test-marker")
    write(client, "events", secret)
    params = {"project_id": PROJECT}
    response = client.get(CHANGES, headers=auth("mirror"), params=params)
    assert response.headers["cache-control"] == "private, no-store"
    wrong_version = client.get(
        CHANGES, headers={**auth("mirror"), "FIP-Version": "v2"}, params=params
    )
    assert wrong_version.status_code == 426
    validate("ApiError", wrong_version.json())
    spec = client.get("/openapi.json").json()
    schema = spec["paths"][CHANGES]["get"]["responses"]["200"]["content"]["application/json"][
        "schema"
    ]
    jsonschema.validate(response.json(), {**schema, "components": spec["components"]})
    cursor = response.json()["next_cursor"]
    peer_cursor = read_page(url, "peer", PROJECT)["next_cursor"]
    for token, query, expected in (
        ("missing", params, 401),
        ("writer", params, 403),
        ("limited", params, 403),
        ("mirror", {"project_id": "other", "cursor": cursor}, 404),
        ("peer", {"project_id": "other", "cursor": peer_cursor}, 422),
        ("peer", {**params, "cursor": cursor}, 422),
        ("mirror", {**params, "limit": 101}, 422),
        ("mirror", {**params, "project_id": [PROJECT, "other"]}, 422),
        ("mirror", {**params, "unknown": 1}, 422),
        ("mirror", {**params, "cursor": "é"}, 422),
        ("mirror", {**params, "cursor": cursor[::-1]}, 422),
        ("mirror", {**params, "cursor": "A" * 513}, 422),
    ):
        denied = client.get(CHANGES, headers=auth(token), params=query)
        assert denied.status_code == expected
        assert "private-test-marker" not in denied.text
        validate("ApiError", denied.json())
    reader["revoked"] = True
    assert (
        client.get(CHANGES, headers=auth("mirror"), params={**params, "cursor": cursor}).status_code
        == 401
    )


def test_changes_budget_and_no_global_counts(stream):
    client, url, _ = stream
    for _ in range(4):
        payload = event()
        payload["knowledge"] = [knowledge(payload["record_id"], text="я" * 11000) for _ in range(2)]
        write(client, "events", payload)
    page = client.get(CHANGES, headers=auth("mirror"), params={"project_id": PROJECT})
    assert len(page.content) <= 131072 and page.json()["has_more"]
    assert "sequence" not in page.text
    assert len(read_page(url, "mirror", PROJECT, page.json()["next_cursor"])["items"]) > 0


def test_conductor_checkpoint_contract(stream):
    client, url, _ = stream
    profile = json.loads(
        (ROOT / "docs/integrations/conductor-checkpoint.schema.json").read_text(encoding="utf-8")
    )
    checkpoint = {
        "mission_id": "mission-4",
        "task_id": "task-8",
        "attempt_id": "attempt-2",
        "correlation_id": "trace-24",
        "checkpoint_id": "cp-7",
        "phase": "progress",
    }
    jsonschema.validate(checkpoint, profile)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({**checkpoint, "lease": "pretend-lock"}, profile)
    report = event(category="implementation", summary=json.dumps(checkpoint))
    report.update(event_type="conductor.checkpoint.v1", status="recorded")
    result = result_record(report["event_id"])
    report["test_results"] = [result]
    write(client, "events", report)
    link = artifact(report["event_id"])
    link["artifact_type"] = "test_report"
    write(client, "artifacts", link)
    acceptance = event(
        category="testing",
        summary=json.dumps({**checkpoint, "checkpoint_id": "cp-8", "phase": "acceptance_evidence"}),
    )
    acceptance.update(
        event_type="conductor.checkpoint.v1",
        status="recorded",
        artifact_refs=[{"artifact_id": link["artifact_id"], "record_id": link["record_id"]}],
        evidence=[
            evidence(PROJECT, report["event_id"]),
            evidence(PROJECT, result["record_id"], kind="test_result"),
        ],
    )
    write(client, "events", acceptance)
    items = read_page(url, "mirror", PROJECT)["items"]
    records = {r["record"]["record_id"]: r["record"] for r in items}
    assert records[result["record_id"]] == result
    assert records[link["record_id"]] == link
    for original in (report, acceptance):
        stored = records[original["record_id"]]
        assert stored == original
        assert stored["provenance"] == "agent_reported"
        assert stored["session_id"] and stored["agent_id"]
        jsonschema.validate(json.loads(stored["summary"]), profile)


def test_ludoscope_profile_and_world_forge_revisions(stream):
    client, url, _ = stream
    analysis = event(category="game_design", summary="Synthetic recommendation with hypothesis")
    analysis.update(event_type="ludoscope.analysis", status="recorded")
    proposed = knowledge(analysis["event_id"])
    proposed.update(
        status="proposed",
        category="game_design",
        title="Ludoscope analysis projection",
        text=json.dumps(
            {
                "subject": "Market restock mechanic",
                "hypotheses": [{"statement": "A visible timer helps"}],
                "recommendations": [{"action": "Show a timer"}],
            }
        ),
    )
    analysis["knowledge"] = [proposed]
    write(client, "events", analysis)
    choice = decision(analysis["event_id"])
    choice.update(
        category="game_design",
        decision_id="restock",
        title="Restock feedback",
        problem="Invisible restock timing",
        choice="Show a timer",
        rationale="Hypothesis only",
        alternatives=["audio cue"],
        consequences=["UI space"],
    )
    write(client, "decisions", choice)
    answers = {
        "simulation": "Model output for a synthetic economy",
        "engineering_test": "Synthetic clock test completed",
        "human_playtest": "Synthetic fixture only, no human participated",
    }
    for origin, answer in answers.items():
        observation = event(
            summary=json.dumps(
                {"question": "When does stock return?", "result": answer, "data_origin": origin}
            )
        )
        observation.update(event_type="experiment.result", status="completed")
        if origin == "engineering_test":
            observation["test_results"] = [result_record(observation["event_id"])]
        write(client, "events", observation)
        ref = artifact(observation["event_id"])
        ref.update(
            artifact_id=origin,
            artifact_type="simulation" if origin == "simulation" else "test_report",
            title=origin,
            uri="https://example.org/reports/" + origin,
        )
        write(client, "artifacts", ref)
    revised = revision(proposed)
    revised.update(text="Compare a timer against an audio cue before choosing.")
    write(client, "knowledge", revised)
    rejected = revision(choice)
    rejected.update(status="Rejected", rationale="No independent human evidence.")
    write(client, "decisions", rejected)
    page = read_page(url, "mirror", PROJECT)
    records = [row["record"] for row in page["items"]]
    experiments = [
        json.loads(r["summary"])
        for r in records
        if r.get("event_type") == "experiment.result"
        and r["category"] == "experiment"
        and r["status"] == "completed"
    ]
    assert {r["data_origin"]: r["result"] for r in experiments} == answers
    assert all(r["provenance"] == "agent_reported" for r in records)
    assert [r["artifact_id"] for r in records if "artifact_id" in r] == list(answers)
    assert [r["status"] for r in records if "decision_id" in r] == ["Proposed", "Rejected"]
    assert revised in records and revised["supersedes"] == proposed["record_id"]

    adapter = os.getenv("CHRONICLE_LUDOSCOPE_ADAPTER")
    if adapter:
        node = os.environ.get("CHRONICLE_LUDOSCOPE_NODE", "node")
        receipt = subprocess.check_output(
            [
                node,
                str(ROOT / "tests" / "ludoscope_adapter.mjs"),
                Path(adapter).resolve(strict=True).as_uri(),
                url,
            ],
            env={
                k: os.environ[k]
                for k in ("PATH", "TMPDIR", "TEMP", "TMP", "NODE_COMPILE_CACHE", "SYSTEMROOT")
                if k in os.environ
            },
            text=True,
            timeout=20,
        )
        additions = read_page(url, "mirror", PROJECT, page["next_cursor"])["items"]
        assert [r["record_type"] for r in additions] == ["AgentEvent", "KnowledgeRecord"]
        assert additions[0]["record"]["event_id"] == receipt
        assert additions[1]["record"]["source_event_ids"] == [receipt]
        assert additions[1]["record"]["status"] == "proposed"
        assert "Do not transmit this sentinel" not in json.dumps(additions)


def test_rebuild_on_missing_anchor_and_grant_rotation(tmp_path):
    reader = grant("mirror", "mirror", ["read"])
    app = create_app(tmp_path / "old.db", [grant(), reader])
    with serve(app) as url, httpx.Client(base_url=url, trust_env=False) as client:
        write(client, "events", event())
        cursor = read_page(url, "mirror", PROJECT)["next_cursor"]
        reader["projects"].append("other")
        with pytest.raises(RuntimeError, match="422"):
            read_page(url, "mirror", PROJECT, cursor)
        reader["projects"].remove("other")
    with serve(create_app(tmp_path / "new.db", [reader])) as url:
        with pytest.raises(RuntimeError, match="409"):
            read_page(url, "mirror", PROJECT, cursor)


def test_maximum_anchor_and_project_containing_slash(stream):
    client, url, grant_data = stream
    item = event()
    item["event_id"] = item["record_id"] = "x" * 256
    write(client, "events", item)
    page = read_page(url, "mirror", PROJECT)
    assert 0 < len(page["next_cursor"]) <= 512
    assert read_page(url, "mirror", PROJECT, page["next_cursor"])["items"] == []
    grant_data["projects"].append("org/game-one")
    assert read_page(url, "mirror", "org/game-one")["items"] == []


def test_independent_client_refuses_to_skip_a_page():
    check = runpy.run_path(str(SCRIPT))["check_progress"]
    for items, after, more in [
        ([], None, False),
        ([], "advanced", True),
        ([], "advanced", False),
        ([], "before", 0),
        ([{}], 1, True),
        ([{}], "before", False),
        ([{}], "x" * 513, False),
    ]:
        with pytest.raises(ValueError):
            check({"items": items, "next_cursor": after, "has_more": more}, "before")
