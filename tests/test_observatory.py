"""Observatory reads synthetic journals only. No configured account or browser needed."""

import json
import sqlite3
from threading import Thread

import httpx
import pytest
from conftest import event
from fip_helpers import base, grant, knowledge, revision
from fip_helpers import event as fip_event

from chronicle.memory_service import MemoryService
from chronicle.observatory import WINDOW, serve, server, snapshot
from chronicle.observatory_demo import populate
from chronicle.store import Store


def test_private_snapshot_endpoint(tmp_path):
    path = tmp_path / "fixture.db"
    cfg = populate(path)
    httpd, url = server(lambda: snapshot(path, "atlas", cfg, True))
    worker = Thread(target=httpd.serve_forever)
    worker.start()
    base, secret = url.split("/#")
    headers = {"Authorization": "Bearer " + secret}
    try:
        assert httpd.server_address[0] == "127.0.0.1"
        with httpx.Client(base_url=base, trust_env=False) as client:
            for file in ["/", "/ui.css", "/ui.js"]:
                res = client.get(file)
                assert res.status_code == 200
                assert secret not in res.text and "atlas" not in res.text
                assert "frame-ancestors 'none'" in res.headers["content-security-policy"]
            for invalid in [
                {},
                {"Authorization": "Bearer x"},
                {**headers, "Host": "example.org"},
                {**headers, "Origin": "https://example.org"},
            ]:
                assert client.get("/snapshot", headers=invalid).status_code == 403
            assert client.get("/fixture.db", headers=headers).status_code == 404
            assert client.get("/snapshot?project=orbit", headers=headers).status_code == 404
            res = client.get("/snapshot", headers=headers)
            assert (
                res.headers["cache-control"] == "no-store"
                and "access-control-allow-origin" not in res.headers
            )
            assert res.status_code == 200 and "orbit" not in res.text and secret not in res.text
            records = res.json()
            assert records["demo"] and len(records["sessions"]) == 2
            assert records["system"]["retries"] == 1
            assert len([e for e in records["events"] if e.get("conflict")]) == 2
            with sqlite3.connect(path) as db:
                db.execute("UPDATE events SET body='bad-json'")
            res = client.get("/snapshot", headers=headers)
            assert res.status_code == 503 and not res.content
    finally:
        httpd.shutdown()
        worker.join()
        httpd.server_close()


def test_exclusion_redaction_and_window(cfg, tmp_path):
    path = tmp_path / "local.db"
    store = Store(path)
    store.set_meta("cwd:w1", "hidden-path")
    store.set_meta("connection", {"status": "failed", "url": "hidden-url"})
    cfg.update(
        collector_url="hidden-url", projects={"p1": {"policy": "local"}, "p2": {"policy": "export"}}
    )
    store.append(
        [
            event(cfg, model="token=hidden-value"),
            *[event(cfg, project="p2") for _ in range(WINDOW + 1)],
        ]
    )
    all_records = snapshot(path, cfg=cfg)
    assert all_records["limited"] and len(all_records["events"]) == WINDOW
    assert all_records["system"]["pending"] == WINDOW + 1
    assert "hidden-" not in json.dumps(all_records)
    records = snapshot(path, "p1", cfg)
    assert records["system"]["pending"] == 0 and "connection" not in records["system"]
    assert not records["limited"] and "[REDACTED]" in json.dumps(records)
    cfg["projects"]["p2"]["policy"] = "exclude"
    assert "p2" not in json.dumps(snapshot(path, cfg=cfg))
    assert snapshot(path, "p2", cfg)["events"] == []
    assert snapshot(path, "p1' OR 1=1 --", cfg)["events"] == []
    assert not snapshot(None)["events"]
    with pytest.raises(sqlite3.OperationalError):
        snapshot(tmp_path / "missing.db")
    assert not (tmp_path / "missing.db").exists()
    with pytest.raises(SystemExit):
        serve(demo=True, database=path)


def test_native_fip_history(tmp_path):
    path = tmp_path / "collector.db"
    service = MemoryService(Store(path))
    origin = fip_event()
    note = knowledge(origin["record_id"])
    origin["knowledge"] = [note]
    service.execute("append_event", {"record": origin, "idempotency_key": "add"}, grant())
    new = revision(note)
    new["text"] = "Separate revision"
    service.execute("register_knowledge", {"record": new, "idempotency_key": "revise"}, grant())
    records = snapshot(path, "game-one")["events"]
    assert len(records) == 4
    assert len([r for r in records if r["memory"]]) == 2
    assert any(r["details"].get("supersedes") == note["record_id"] for r in records)
    assert not snapshot(path, "other")["events"]
    assert snapshot(path, "game-one")["sessions"][0]["status"] == "Unknown"
    session = dict(
        base(status="Running"),
        task="Sample",
        started_at=origin["timestamp"],
        ended_at=None,
        last_activity=origin["timestamp"],
    )
    first = fip_event()
    first["session"] = session
    service.execute("append_event", {"record": first, "idempotency_key": "start"}, grant())
    closed = fip_event()
    closed["session"] = dict(revision(session), status="Completed", ended_at=closed["timestamp"])
    service.execute("append_event", {"record": closed, "idempotency_key": "end"}, grant())
    assert [s["status"] for s in snapshot(path, "game-one")["sessions"]] == ["Completed"]


def test_history_http_boundary(tmp_path):
    path = tmp_path / "demo.db"
    cfg = populate(path)
    httpd, url = server(lambda **kw: snapshot(path, "atlas", cfg, True, **kw))
    worker = Thread(target=httpd.serve_forever)
    worker.start()
    base_url, secret = url.split("/#")
    headers = {"Authorization": "Bearer " + secret}
    try:
        with httpx.Client(base_url=base_url, trust_env=False) as client:
            for invalid in [
                {},
                {"Authorization": "Bearer x"},
                {**headers, "Host": "example.org"},
                {**headers, "Origin": "https://example.org"},
            ]:
                assert client.post("/history", headers=invalid, json={}).status_code == 403
            assert client.get("/history", headers=headers).status_code == 404
            assert client.post("/history", headers=headers, content="{}").status_code == 400
            for body in [
                None,
                [],
                {"project": "orbit"},
                {"project": ""},
                {"limit": -1},
                {"order": "ASC; DELETE FROM events"},
                {"kind": ["SessionStart"]},
                {"start": "2025-02-29"},
                {"start": "2025-12-01", "end": "2025-11-30"},
                {"query": "s" * 161},
                {"source": "untrusted"},
                {"cursor": "guessed"},
            ]:
                response = client.post("/history", headers=headers, json=body)
                assert response.status_code == 400 and not response.content
            response = client.post("/history", headers=headers, json={"view": "memory"})
            assert response.headers["cache-control"] == "no-store"
            assert "orbit" not in response.text and secret not in response.text
            records = response.json()
            assert len(records["events"]) == 2 and not records["next"]
            assert all(i["project"] == "atlas" and i["memory"] for i in records["events"])
            scoped = {"cursor": records["cursor"], "view": "all"}
            assert client.post("/history", headers=headers, json=scoped).status_code == 400
            diagnostic = client.post("/history", headers=headers, json={"query": "orbit"})
            assert diagnostic.json()["events"] == []
    finally:
        httpd.shutdown()
        worker.join()
        httpd.server_close()


@pytest.mark.parametrize("order", ["asc", "desc"])
def test_history_fixed_watermarks_and_opaque_cursors(cfg, tmp_path, order):
    from chronicle.observatory_history import Cursors, InvalidQuery

    path = tmp_path / "local.db"
    store = Store(path)
    service = MemoryService(store)
    cursors = Cursors()
    project = "game-one"
    events = [event(cfg, project=project) for _ in range(114)]
    store.append([*events, event(cfg, project="hidden")])
    cfg["projects"] = {"hidden": {"policy": "exclude"}}
    original = fip_event()
    original["knowledge"] = [knowledge(original["record_id"])]
    service.execute("append_event", {"record": original, "idempotency_key": "first"}, grant())
    # Clock ties must never determine whether a receipt is skipped or duplicated.
    with sqlite3.connect(path) as db:
        for table in ["events", "fip_records"]:
            db.execute(f"UPDATE {table} SET received_at='2026-03-01T10:00:00+00:00'")
    expected = {(e["ledger"], e["id"]) for e in snapshot(path, cfg=cfg)["events"]}
    assert len(expected) > 114

    def read(**kw):
        return snapshot(path, cfg=cfg, history=dict(order=order, **kw), cursors=cursors)

    first = read()
    assert len(first["events"]) == 50 and first["next"]
    # Independent connections append between page requests on BOTH journals.
    Store(path).append([event(cfg, project=project)])
    service.execute("append_event", {"record": fip_event(), "idempotency_key": "second"}, grant())
    assert read(cursor=first["cursor"])["events"] == first["events"]
    with pytest.raises(InvalidQuery):
        read(cursor=first["next"], project=project)
    with pytest.raises(InvalidQuery):
        read(cursor=first["next"], query="edited")
    seen = []
    page = first
    for _ in range(4):
        assert page["at"] == first["at"]
        assert "hidden" not in json.dumps(page)
        seen.extend((e["ledger"], e["id"]) for e in page["events"])
        if not page["next"]:
            break
        page = read(cursor=page["next"])
    assert not page["next"]
    assert len(seen) == len(set(seen)) and set(seen) == expected
    ids = [e["event_id"] for e in events]
    assert [eid for ledger, eid in seen if ledger == "events"] == (
        ids if order == "asc" else ids[::-1]
    )
    cfg["projects"][project] = {"policy": "exclude"}
    with pytest.raises(InvalidQuery):
        read(cursor=first["next"])
    assert not read()["events"]


def test_history_sparse_search_scans_redacted_projection_only(cfg, tmp_path):
    from chronicle.observatory_history import SCAN_LIMIT, Cursors

    path = tmp_path / "history.db"
    old = event(cfg, session="early", model="Граница token=sensitivefixture")
    old["occurred_at"] = "2024-01-02T03:00:00+06:00"
    old["project"]["remote"] = "hidden-remote"
    Store(path).append([old, *[event(cfg) for _ in range(SCAN_LIMIT)]])
    cursors = Cursors()

    def read(**params):
        return snapshot(path, history=params, cursors=cursors)

    params = dict(
        query="ГРАНИЦА early",
        project="p1",
        source="observed",
        kind="SessionStart",
        start="2024-01-01",
        end="2024-01-01",
    )
    start = read(**params)
    assert start["scanned"] == SCAN_LIMIT and not start["events"] and start["next"]
    match = read(**params, cursor=start["next"])
    assert match["scanned"] == 1 and not match["next"]
    assert match["events"][0]["id"] == old["event_id"]
    assert "sensitivefixture" not in json.dumps(match)
    for search in ["hidden-remote", "sensitivefixture"]:
        assert not read(query=search, order="asc")["events"]
    assert not read(project="p1' OR 1=1 --")["events"]
    assert not read(start="2024-01-02", order="asc", session="early")["events"]


def test_diagnostics_and_identical_session_names(cfg, tmp_path):
    from chronicle.observatory_history import Cursors

    path = tmp_path / "ambiguous.db"
    store = Store(path)
    store.set_meta(
        "connection",
        {
            "status": "failed",
            "code": "https://private-url.example/log",
            "at": {"value": "hidden"},
            "status_code": 503,
        },
    )
    store.set_meta("last_error", {"code": "invalid_spool", "at": "2026-01-19T13:00:00+06:00"})
    origin = fip_event()
    store.append(
        [event(cfg, project="game-one", agent_id=origin["agent_id"], session=origin["session_id"])]
    )
    MemoryService(store).execute(
        "append_event", {"record": origin, "idempotency_key": "first"}, grant()
    )
    data = snapshot(path, cfg=cfg)
    assert data["system"]["connection"] == {"status": "failed", "status_code": 503}
    assert data["system"]["last_error"]["at"] == "2026-01-19T07:00:00+00:00"
    assert len(data["sessions"]) == 2
    for ledger in ("events", "fip_records"):
        page = snapshot(
            path,
            cfg=cfg,
            cursors=Cursors(),
            history={
                "session": origin["session_id"],
                "agent": origin["agent_id"],
                "ledger": ledger,
            },
        )
        assert {e["ledger"] for e in page["events"]} == {ledger}


def test_history_explicit_null_agent_and_project_picker(cfg, tmp_path):
    from chronicle.observatory_history import Cursors

    path = tmp_path / "picker.db"
    store = Store(path)
    store.append([event(cfg, project=f"p-{i:04}") for i in range(506)])
    data = snapshot(path)
    assert data["project_limit"] and len(data["projects"]) == 500
    assert "p-0505" not in data["projects"]
    assert (
        snapshot(path, history={"project": "p-0505"}, cursors=Cursors())["events"][0]["project"]
        == "p-0505"
    )
    session = fip_event()
    with sqlite3.connect(path) as db:
        # Legacy imports may lack an explicit FIP agent. Explicit null must
        # never act as a wildcard matching another agent's otherwise equal IDs.
        from chronicle.fip_store import Ledger

        Ledger(store)
        for i, agent in enumerate((None, "named")):
            item = dict(session, agent_id=agent, record_id=f"fixture-{i}")
            db.execute(
                "INSERT INTO fip_records(record_id,project_id,agent_id,kind,entity_id,revision,body,received_at) VALUES(?,?,?,?,?,?,?,?)",
                (
                    item["record_id"],
                    "game-one",
                    agent or "",
                    "AgentEvent",
                    str(i),
                    1,
                    json.dumps(item),
                    item["timestamp"],
                ),
            )
    page = snapshot(
        path,
        history={
            "session": session["session_id"],
            "agent": "",
            "computer": "",
            "ledger": "fip_records",
        },
        cursors=Cursors(),
    )
    assert [r["id"] for r in page["events"]] == ["fixture-0"]


def test_history_interleaves_two_large_journals_with_clock_corrections(cfg, tmp_path):
    """Late receipts retain ledger order even if the source clock moves backwards."""
    from chronicle.fip_store import Ledger
    from chronicle.observatory_history import Cursors

    path = tmp_path / "clock.db"
    store = Store(path)
    Ledger(store)
    local = [event(cfg, project="game-one") for _ in range(120)]
    store.append(local)
    fip = [fip_event() for _ in range(120)]
    with sqlite3.connect(path) as db:
        for i, record in enumerate(fip):
            # Two backwards jumps and many identical receipt timestamps.
            stamp = f"2026-03-01T10:00:{i % 40:02}+00:00"
            db.execute("UPDATE events SET received_at=? WHERE seq=?", (stamp, i + 1))
            db.execute(
                """INSERT INTO fip_records(record_id,project_id,agent_id,kind,entity_id,revision,body,received_at)
                   VALUES(?,'game-one','agent-a','AgentEvent',?,1,?,?)""",
                (record["record_id"], record["event_id"], json.dumps(record), stamp),
            )
    cursors = Cursors()
    result = []
    cursor = ""
    for _ in range(5):
        page = snapshot(path, history={"cursor": cursor}, cursors=cursors)
        result.extend(page["events"])
        cursor = page["next"]
        if not cursor:
            break
    assert cursor is None
    assert [r["id"] for r in result if r["ledger"] == "events"] == [
        item["event_id"] for item in reversed(local)
    ]
    assert [r["id"] for r in result if r["ledger"] == "fip_records"] == [
        item["record_id"] for item in reversed(fip)
    ]
