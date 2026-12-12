"""Opt-in real Notion transport probe. Never install an Observatory in the sandbox."""

import os
import time
import uuid
from pathlib import Path

import pytest

from chronicle.agent import Agent
from chronicle.config import atomic_json
from chronicle.notion import Publisher, prop
from chronicle.transport import TransportError


@pytest.mark.skipif(
    os.environ.get("CHRONICLE_LIVE_NOTION") != "1", reason="Live Notion opt-in not configured"
)
def test_real_notion_create_update_read_cleanup(cfg, monkeypatch):
    parent = str(uuid.UUID(os.environ["CHRONICLE_TEST_NOTION_PAGE_ID"]))
    token = Path(os.environ["CHRONICLE_TEST_NOTION_TOKEN_FILE"])
    # Never fall back to a normal publisher credential.
    if not token.is_absolute() or token.is_symlink() or not token.is_file():
        pytest.fail("A dedicated private token file is required")
    monkeypatch.delenv("NOTION_TOKEN", raising=False)
    monkeypatch.setenv("NOTION_TOKEN_FILE", str(token))
    store = Agent(cfg).store
    p = Publisher(store, cfg)
    blocks = list(p.pages(f"/blocks/{parent}/children"))
    if not any(
        item.get("plain_text") == "CC-NOTION-PROBE-20261212"
        for block in blocks
        for item in block.get("paragraph", {}).get("rich_text", [])
    ):
        pytest.fail("Missing synthetic acceptance marker")
    title = "Chronicle probe " + uuid.uuid4().hex
    body = {
        "parent": {"type": "page_id", "page_id": parent},
        "properties": {"title": prop("title", title)},
    }
    owned = []
    directory = Path(os.environ["CHRONICLE_TEST_RECEIPTS"])
    if not directory.is_absolute() or directory.is_symlink():
        pytest.fail("A new absolute receipt directory is required")
    directory.mkdir(mode=0o700, exist_ok=False)
    receipt = directory / "probe.json"

    def record(stage):
        atomic_json(receipt, dict(stage=stage, title=title, parent=parent, created=owned))

    record("pending")

    def find():
        rows = [
            b
            for b in p.pages(f"/blocks/{parent}/children")
            if b.get("child_page", {}).get("title") == title
        ]
        assert len(rows) <= 1
        return rows[0] if rows else None

    send = p.call

    def lose_ack(method, path, body=None):
        result = send(method, path, body)
        if method == "POST" and path == "/pages":
            owned.append(str(uuid.UUID(result["id"])))
            record("created")
            raise TransportError()
        return result

    try:
        # Only the response loss is injected. The service must actually commit.
        monkeypatch.setattr(p, "call", lose_ack)
        with pytest.raises(TransportError):
            p.create_once(title, find, "/pages", body)
        assert len(owned) == 1
        p = Publisher(store, cfg)
        for _ in range(5):
            if find():
                break
            time.sleep(2)
        assert find() is not None
        for _ in range(2):
            assert p.create_once(title, find, "/pages", body)["id"] == owned[0]
        path = "/pages/" + owned[0]
        p.call("PATCH", path, {"properties": {"title": prop("title", title + " updated")}})
        page = p.call("GET", path)
        assert page["id"] == owned[0]
        assert page["properties"]["title"]["title"][0]["plain_text"] == title + " updated"
    finally:
        for page_id in owned:
            result = send("PATCH", "/pages/" + page_id, {"in_trash": True})
            assert result["id"] == page_id and result["in_trash"]
            assert send("GET", "/pages/" + page_id)["in_trash"] is True
            record("cleanup_verified")
