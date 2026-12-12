import json
from pathlib import Path

import pytest
from conftest import event, grant
from fastapi.testclient import TestClient
from fip_helpers import event as external_event

from chronicle.agent import Agent
from chronicle.collector import create_app
from chronicle.events import validate_event
from chronicle.fip_client import FipClient
from chronicle.memory import record
from chronicle.state import build_state
from chronicle.transport import TransportError


def test_sessions_and_checkpoints_do_not_cross_projects(cfg):
    agent = Agent(cfg)
    sources = [event(cfg, project=p) for p in ("p1", "p2")]
    agent.store.append(sources)
    agent.checkpoint()
    assert {e["project_id"] for e in agent.store.events() if e["kind"] == "Checkpoint"} == {
        "p1",
        "p2",
    }
    sessions = build_state(sources)["sessions"]
    assert [s["event_ids"] for s in sessions] == [[e["event_id"]] for e in sources]


def test_exclude_applies_to_explicit_reports_and_new_bindings(cfg, report, tmp_path):
    agent = Agent(cfg)
    cfg["projects"]["p1"] = {"policy": "exclude", "name": "one", "remote": ""}
    with pytest.raises(ValueError):
        record(agent.store, cfg, "p1", "s", report)
    cfg["bindings"][str(tmp_path.resolve())] = "p1"
    path = tmp_path / "chronicle" / "spool"
    path.mkdir()
    (path / "sample.json").write_text(json.dumps({"cwd": str(tmp_path), "event": event(cfg)}))
    assert agent.drain() == 0
    assert agent.store.stats()["total"] == 0


def test_reject_contradictory_evidence_and_unexpected_objects(cfg):
    e = event(cfg, "PostToolUse", tool_input={"command": "pytest"}, tool_response={"exit_code": 1})
    for changes in (
        {"test_status": "Passed"},
        {"tool_name": {"prompt": "sensitive"}},
        {"report": {}},
    ):
        with pytest.raises(ValueError):
            validate_event({**e, "payload": {**e["payload"], **changes}})


def test_late_timeout_cannot_undo_success(tmp_path, monkeypatch):
    client = FipClient("https://example.invalid", "synthetic", tmp_path / "q.db", "one")

    def timeout(*_):
        with client.store.connect() as c:
            c.execute("""UPDATE fip_outbox SET state='delivered', response='{}'""")
        raise TransportError()

    monkeypatch.setattr(client, "_send", timeout)
    assert (
        client.call("append_event", {"idempotency_key": "timeout", "record": external_event()})
        == {}
    )
    assert client.status() == {"delivered": 1}


def test_scoped_pagination_and_contract(tmp_path, cfg):
    app = create_app(tmp_path / "collector.db", [grant("read", ["read"], projects=["p2"])])
    items = [event(cfg, project=p) for p in ("p1", "p2", "p1", "p2")]
    app.state.store.append(items)
    c = TestClient(app, headers={"Authorization": "Bearer read"})
    for after, seq in ((0, 2), (2, 4)):
        page = c.get(f"/v1/activity?limit=1&after={after}").json()
        assert page["next_after"] == seq
        assert [e["project_id"] for e in page["events"]] == ["p2"]
    for name in ("openapi.yaml", "docs/openapi.json"):
        assert app.openapi() == json.loads(
            (Path(__file__).parents[1] / name).read_text(encoding="utf-8")
        )


def test_pause_preserves_acknowledged_hook_and_excluded_backfill(cfg, tmp_path, monkeypatch):
    from chronicle.cli import main
    from chronicle.config import save
    from chronicle.hook import capture

    monkeypatch.setenv("CHRONICLE_HOME", cfg["home"])
    capture({"cwd": str(tmp_path), "hook_event_name": "Stop", "session_id": "x"}, cfg)
    cfg["paused"] = True
    assert Agent(cfg).drain() == 0
    assert len(list((Path(cfg["home"]) / "spool").glob("*.json"))) == 1
    cfg["paused"] = False
    cfg["projects"]["p1"] = {"name": "excluded", "policy": "exclude", "remote": ""}
    save(cfg)
    source = tmp_path / "event.jsonl"
    source.write_text(json.dumps(event(cfg)))
    assert main(["backfill", str(source), "--consent"]) == 1
    assert Agent(cfg).store.stats()["total"] == 0


def test_session_component_boundaries(cfg):
    a = event(cfg, session="s:one", agent_id="a")
    b = event(cfg, session="s", agent_id="one:a")
    assert len({s["key"] for s in build_state([a, b])["sessions"]}) == 2
    for changes in ({"turn_id": {"secret": "synthetic"}}, {"payload": {"tool_name": 1}}):
        with pytest.raises(ValueError):
            validate_event({**a, **changes})


def test_checkpoint_does_not_inspect_a_rebound_worktree(cfg, tmp_path, monkeypatch):
    agent = Agent(cfg)
    agent.store.append([event(cfg)])
    agent.store.set_meta("cwd:w1", str(tmp_path))
    cfg["bindings"][str(tmp_path)] = "different"
    monkeypatch.setattr(
        "chronicle.agent.snapshot", lambda *_: pytest.fail("cross-project snapshot")
    )
    agent.checkpoint()
    assert "files" not in agent.store.events()[-1]["payload"]


def test_unrelated_ack_is_not_delivery(tmp_path, monkeypatch):
    fixture = Path(__file__).parents[1] / "contracts/fip/v1/examples/bootstrap.response.json"
    monkeypatch.setattr(
        "chronicle.fip_client.request", lambda *_: json.loads(fixture.read_text(encoding="utf-8"))
    )
    client = FipClient("https://example.invalid", "synthetic", tmp_path / "q.db", "one")
    assert (
        client.call("append_event", {"idempotency_key": "wrong", "record": external_event()})[
            "status"
        ]
        == "queued"
    )
    assert client.status() == {"pending": 1}


def test_two_nodes_one_project_crash_and_replay(tmp_path, monkeypatch):
    import os
    import subprocess
    import sys
    from concurrent.futures import ThreadPoolExecutor

    from conftest import serve

    from chronicle.config import initialize, load, save

    agents = []
    for i in range(2):
        cfg = initialize(tmp_path / f"node-{i}")
        cfg.update(autostart=False, allow_loopback_http=True)
        project = tmp_path / f"checkout-{i}"
        project.mkdir()
        cfg["projects"]["p1"] = {"name": "Shared", "remote": "", "policy": "export"}
        cfg["bindings"][str(project.resolve())] = "p1"
        save(cfg)
        # Exit abruptly after durable capture, before a worker can run.
        exited = subprocess.run(
            [
                sys.executable,
                "-c",
                "import os; from chronicle.config import load; from chronicle.hook import capture; "
                "capture(dict(cwd=os.getcwd(),hook_event_name='Stop',session_id='common'),load()); os._exit(17)",
            ],
            cwd=project,
            env={**os.environ, "CHRONICLE_HOME": cfg["home"]},
            timeout=30,
        )
        assert exited.returncode == 17
        agent = Agent(load(cfg["home"]))
        assert agent.drain() == 1
        agents.append(agent)
    grants = [
        grant(f"test-{i}", ["write"], a.cfg["computer_id"], ["p1"]) for i, a in enumerate(agents)
    ]
    app = create_app(tmp_path / "server.db", grants)

    def send(pair):
        i, agent = pair
        from chronicle.transport import request

        row = agent.store.pending(float("inf"))[0]
        accepted = request(
            "POST",
            url + "/v1/events",
            {"events": [json.loads(row["body"])]},
            {"Authorization": f"Bearer test-{i}"},
        )
        return accepted["accepted"]

    with serve(app) as url, ThreadPoolExecutor(2) as pool:
        first = list(pool.map(send, enumerate(agents)))
        # Drop both acknowledgments locally. Reconnect with the original pending rows.
        for i, agent in enumerate(agents):
            monkeypatch.setenv("CHRONICLE_WRITE_TOKEN", f"test-{i}")
            agent.cfg["collector_url"] = url
            assert agent.sync(force=True) == 1
            assert agent.store.stats()["pending"] == 0
    events = app.state.store.events("p1")
    assert len(events) == 2
    assert {e["event_id"] for e in events} == {ids[0] for ids in first}
    assert len(build_state(events)["sessions"]) == 2


@pytest.mark.parametrize(
    ("field", "attribute", "bad"),
    [
        ("Decisions", "id", ["ADR"]),
        ("Decisions", "supersedes", {"id": "ADR"}),
        ("Problems", "id", {}),
        ("Problems", "resolves", [["BUG"]]),
    ],
)
def test_invalid_links_do_not_break_project_state(cfg, report, field, attribute, bad):
    report[field][0][attribute] = bad
    report["Problems"][0]["status"] = "Resolved"
    item = event(cfg)
    item.update(kind="MemoryReport", evidence="agent_reported", payload={"report": report})
    with pytest.raises(ValueError):
        validate_event(item)
    # A legacy malformed claim must not make unrelated activity inaccessible.
    state = build_state([item, event(cfg)])
    assert len(state["sessions"]) == 1
