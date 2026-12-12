"""Local snapshots. Only restore trusted snapshots into a new, offline home."""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .config import ProcessLock, atomic_json, home, load
from .events import now

DATABASES = ("events.db", "fip-client.db")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot(source, target):
    if source.is_symlink() or not source.is_file():
        raise ValueError("Expected a regular database")
    with (
        closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src,
        closing(sqlite3.connect(target)) as dst,
    ):
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed")


def backup(destination: Path):
    root = home()
    with ProcessLock(root / "worker.lock"), ProcessLock(root / "config.lock"):
        cfg = load()
        if any((root / "spool").glob("*.json")):
            raise ValueError("Drain spool before backup")
        if not (root / "events.db").is_file():
            raise ValueError("No journal found")
        destination.mkdir(mode=0o700)
        files = {}
        for name in DATABASES:
            if (root / name).exists():
                snapshot(root / name, destination / name)
                files[name] = digest(destination / name)
        # Re-enable external integrations deliberately after recovery.
        offline = {
            k: cfg[k]
            for k in (
                "computer_id",
                "schema_version",
                "mode",
                "sync_seconds",
                "checkpoint_seconds",
                "stale_seconds",
                "publish_seconds",
                "retention_days",
                "bindings",
                "exclude",
            )
        }
        offline.update(
            paused=True,
            autostart=False,
            collector_url="",
            notion_parent="",
            projects={
                pid: {
                    "name": p["name"],
                    "remote": p["remote"],
                    "policy": "exclude" if p["policy"] == "exclude" else "local",
                }
                for pid, p in cfg["projects"].items()
            },
        )
        atomic_json(destination / "settings.json", offline)
        files["settings.json"] = digest(destination / "settings.json")
        if any((root / "spool").glob("*.json")):
            raise ValueError("New events arrived, retry with idle agents")
        manifest = {"format": 1, "created_at": now(), "sha256": files}
        atomic_json(destination / "snapshot.json", manifest)
        return manifest


def restore(source: Path, destination: Path):
    manifest = json.loads((source / "snapshot.json").read_text(encoding="utf-8"))
    files = manifest["sha256"]
    if manifest["format"] != 1 or set(files) not in (
        {"settings.json", "events.db"},
        {"settings.json", *DATABASES},
    ):
        raise ValueError("Unknown or incomplete snapshot")
    for name, expected in files.items():
        path = source / name
        if path.is_symlink() or digest(path) != expected:
            raise ValueError("Damaged snapshot")
    settings = json.loads((source / "settings.json").read_text(encoding="utf-8"))
    if (
        settings["schema_version"] != 1
        or not settings["paused"]
        or settings["collector_url"]
        or settings["notion_parent"]
        or settings["autostart"]
        or any(p["policy"] not in {"local", "exclude"} for p in settings["projects"].values())
    ):
        raise ValueError("Unsupported or active snapshot configuration")
    destination.mkdir(mode=0o700)
    for name in DATABASES:
        if name in files:
            target = "recovered-fip-client.db" if name == "fip-client.db" else name
            snapshot(source / name, destination / target)
    # Configuration is the completion marker. Partial restores never start a worker.
    atomic_json(destination / "config.json", settings)
    return {"restored": True, "paused": True, "autostart": False, "export_enabled": False}
