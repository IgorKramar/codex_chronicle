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
