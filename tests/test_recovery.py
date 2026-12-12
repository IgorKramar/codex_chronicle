import sqlite3

import pytest
from conftest import event

from chronicle.agent import Agent
from chronicle.config import ProcessLock, load, save
from chronicle.recovery import backup, restore


def test_recover_offline_and_do_not_overwrite(tmp_path, cfg, monkeypatch):
    monkeypatch.setenv("CHRONICLE_HOME", cfg["home"])
    cfg.update(
        collector_url="https://example.invalid",
        notion_parent="example",
        notion_token_file="private",
    )
    cfg["projects"]["p1"] = {"name": "demo", "remote": "", "policy": "export"}
    save(cfg)
    a = Agent(cfg)
    e = event(cfg)
    a.store.append([e])
    a.store.set_meta("notion:uncertain:test", True)
    base = tmp_path / "backup"
    dest = tmp_path / "restored"
    with ProcessLock(tmp_path / "chronicle" / "worker.lock"), pytest.raises(RuntimeError):
        backup(base)
    with sqlite3.connect(a.store.location) as live:
        live.execute("PRAGMA wal_autocheckpoint=0")
        a.store.append([event(cfg)])
        backup(base)
    assert "private" not in (base / "settings.json").read_text()
    restore(base, dest)
    restored = load(dest)
    assert restored["paused"] and not restored["collector_url"] and not restored["notion_parent"]
    assert restored["projects"]["p1"]["policy"] == "local"
    store = Agent(restored).store
    assert store.stats() == {"total": 2, "pending": 2}
    assert store.get_meta("notion:uncertain:test")
    assert store.events()[0]["event_id"] == e["event_id"]
    with pytest.raises(FileExistsError):
        restore(base, dest)
    (base / "events.db").write_bytes(b"damage")
    with pytest.raises(ValueError):
        restore(base, tmp_path / "rejected")
    assert not (tmp_path / "rejected").exists()


def test_unconfirmed_fip_writes_stay_detached(tmp_path, cfg, monkeypatch):
    from pathlib import Path

    from fip_helpers import event as sample

    from chronicle.fip_client import FipClient
    from chronicle.transport import TransportError

    monkeypatch.setenv("CHRONICLE_HOME", cfg["home"])
    Agent(cfg)
    client = FipClient(
        "https://example.invalid", "synthetic", Path(cfg["home"]) / "fip-client.db", "test"
    )

    def offline(*_):
        raise TransportError()

    monkeypatch.setattr(client, "_send", offline)
    client.call("append_event", {"record": sample(), "idempotency_key": "offline"})
    backup(tmp_path / "snapshot")
    dest = tmp_path / "recovered"
    restore(tmp_path / "snapshot", dest)
    assert not (dest / "fip-client.db").exists()
    with sqlite3.connect(dest / "recovered-fip-client.db") as db:
        assert db.execute("SELECT state FROM fip_outbox").fetchall() == [("pending",)]
