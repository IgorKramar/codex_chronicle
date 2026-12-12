"""Real wall-clock durability probe. No accelerated clock or public listener.

Default run lasts 12 hours. --seconds <43200 is explicitly a smoke test.
State, synthetic credentials and SQLite files stay in an external private directory.
"""

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import socket
import sqlite3
import subprocess
import sys
import time
import uuid
from contextlib import closing
from pathlib import Path

import chronicle
from chronicle.config import atomic_json
from chronicle.fip_client import FipClient
from chronicle.memory_service import record_base
from chronicle.transport import request


def resident_kib(pid):
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    except OSError:
        pass
    return None


def audit(directory, expected):
    with closing(
        sqlite3.connect((directory / "collector.db").as_uri() + "?mode=ro", uri=True)
    ) as db:
        rows = list(db.execute("SELECT record_id FROM fip_records ORDER BY seq"))
        if [row[0] for row in rows] != expected:
            raise RuntimeError("Missing, reordered or duplicate receipts")
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise RuntimeError("Corrupt ledger")


def source_revision():
    root = Path(__file__).resolve().parents[1]
    matches = Path(chronicle.__file__).resolve() == root / "src/chronicle/__init__.py"

    try:
        if matches and not subprocess.check_output(
            ["git", "status", "--porcelain", "--", "src", "scripts/soak_test.py"],
            cwd=root,
            stderr=subprocess.DEVNULL,
        ):
            return subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL
            ).strip()
    except (OSError, subprocess.CalledProcessError):
        pass
    return None


def qualifies(target, elapsed, samples, outages):
    # At most 20% slack for startup, retries and slow disks at a 60s cadence.
    return target >= 43200 and elapsed >= target and samples >= 576 and outages >= 29


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=43200)
    parser.add_argument("--interval", type=float, default=60)
    args = parser.parse_args()
    if args.seconds < 1 or not math.isfinite(args.interval) or args.interval <= 0:
        parser.error("positive duration and interval required")
    if args.seconds >= 43200 and args.interval > 60:
        parser.error("Use a cadence of at most 60s for qualification")
    directory = args.directory.resolve()
    if not __debug__:
        parser.error("Assertions must be enabled")
    if directory.exists():
        parser.error("Use a new directory; existing evidence must not be overwritten")
    directory.mkdir(mode=0o700, parents=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    token = uuid.uuid4().hex
    auth = directory / "auth.json"
    atomic_json(
        auth,
        [
            {
                "sha256": hashlib.sha256(token.encode()).hexdigest(),
                "principal_id": "soak-agent",
                "agent_id": "soak-agent",
                "scopes": ["read", "write"],
                "projects": ["synthetic-soak"],
                "allow_content": True,
            }
        ],
    )
    env = {
        **os.environ,
        "CHRONICLE_AUTH_FILE": str(auth),
        "CHRONICLE_DATABASE": str(directory / "collector.db"),
    }
    # A soak must never inherit a live Notion publisher or export real projects.
    for name in ("NOTION_PARENT", "NOTION_PARENT_PAGE_ID", "NOTION_TOKEN", "NOTION_TOKEN_FILE"):
        env.pop(name, None)
    log = (directory / "collector.log").open("ab")
    server = None

    def start_server():
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "chronicle.collector:create_app",
                "--factory",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--no-access-log",
            ],
            env=env,
            stdout=log,
            stderr=log,
        )
        for _ in range(300):
            try:
                request("GET", url + "/healthz")
                return process
            except Exception:
                if process.poll() is not None:
                    raise RuntimeError("Collector failed to start; inspect private log") from None
                time.sleep(0.1)
        process.terminate()
        raise RuntimeError("Collector startup timeout")

    started = time.monotonic()
    status = {
        "status": "Running",
        "started_at": dt.datetime.now(dt.UTC).isoformat(),
        "target_seconds": args.seconds,
        "qualifies_for_12h": args.seconds >= 43200,
        "notion": "not tested; dedicated credential absent",
        "generated_events": 0,
        "restarts": 0,
        "outage_queue_checks": 0,
        "samples": 0,
    }
    status["interval_seconds"] = args.interval
    status["errors"] = 0
    status["max_delivery_ms"] = 0.0
    status["checkout"] = source_revision()
    if args.seconds >= 43200 and not status["checkout"]:
        parser.error("Long probes require a clean source checkout and matching PYTHONPATH")
    status["probe_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    expected = []
    client = FipClient(url, token, directory / "outbox.db", "soak-computer", True)
    try:
        server = start_server()
        while time.monotonic() - started < args.seconds:
            cycle = status["samples"]
            if cycle % 20 == 0:
                if status["checkout"] != source_revision():
                    raise RuntimeError("Probe source changed")
                if cycle % 40 == 0:
                    server.kill()
                else:
                    server.terminate()
                server.wait(timeout=10)
                server = None
            rid = str(uuid.uuid4())
            body = {
                **record_base(
                    rid,
                    "synthetic-soak",
                    agent_id="soak-agent",
                    status="recorded",
                    provenance="agent_reported",
                ),
                "event_id": rid,
                "event_type": "soak_checkpoint",
                "category": "testing",
                "summary": "Synthetic real-time durability checkpoint",
                "knowledge": [],
                "test_results": [],
            }
            call = {"record": body, "idempotency_key": rid}
            sent = time.monotonic()
            answer = client.call("append_event", call)
            if server is None:
                assert answer["status"] == "queued"
                status["outage_queue_checks"] += 1
                server = start_server()
                status["restarts"] += 1
            client.flush(force=True)
            delivery = time.monotonic() - sent
            status["max_delivery_ms"] = max(status["max_delivery_ms"], round(delivery * 1000, 3))
            if client.status() != {"delivered": cycle + 1}:
                raise RuntimeError("Undrained queue after recovery")
            # Reopen persistent outbox, resend same operation and confirm original acknowledgement.
            client = FipClient(url, token, directory / "outbox.db", "soak-computer", True)
            replay = client.call("append_event", call)
            assert replay["data"].get("accepted") is True
            # A second outbox bypasses the first client's cached ACK.
            remote_replay = FipClient(url, token, directory / "replay.db", "second", True)
            assert remote_replay.call("append_event", call) == replay
            expected.append(rid)
            status["generated_events"] += 1
            if cycle % 20 == 0:
                audit(directory, expected)
            sample = dict(
                cycle=cycle,
                elapsed_s=round(time.monotonic() - started, 3),
                outage=cycle % 20 == 0,
                delivery_ms=round(delivery * 1000, 3),
                collector_kib=resident_kib(server.pid),
                client_kib=resident_kib(os.getpid()),
                disk_bytes=sum(p.stat().st_size for p in directory.iterdir() if p.is_file()),
                delivered=len(expected),
                pending=0,
                events_per_s=round(len(expected) / (time.monotonic() - started), 4),
            )
            with (directory / "samples.jsonl").open("a", encoding="utf-8") as samples:
                samples.write(json.dumps(sample) + "\n")
            status.update(
                samples=cycle + 1,
                elapsed_seconds=round(time.monotonic() - started, 3),
                cpu_seconds=round(sum(os.times()[:4]), 3),
                updated_at=dt.datetime.now(dt.UTC).isoformat(),
            )
            try:
                import resource

                status["peak_rss_platform_units"] = resource.getrusage(
                    resource.RUSAGE_SELF
                ).ru_maxrss
            except ImportError:
                status["peak_rss_platform_units"] = None
            atomic_json(directory / "status.json", status)
            time.sleep(min(args.interval, max(0, args.seconds - (time.monotonic() - started))))
        audit(directory, expected)
        summary = client.call(
            "get_daily_summary", {"project_id": "synthetic-soak", "since": status["started_at"]}
        )
        assert summary["data"]["counts"]["events"] == status["generated_events"]
        elapsed = time.monotonic() - started
        if status["checkout"] != source_revision():
            raise RuntimeError("Probe source changed")
        if args.seconds >= 43200 and not qualifies(
            args.seconds, elapsed, status["samples"], status["outage_queue_checks"]
        ):
            raise RuntimeError("Insufficient sampling coverage")
        status.update(
            status="Passed" if args.seconds >= 43200 else "SmokePassed",
            elapsed_seconds=round(elapsed, 3),
            finished_at=dt.datetime.now(dt.UTC).isoformat(),
            duplicate_free=True,
        )
    except Exception as exc:
        status.update(status="Failed", errors=1, error_type=type(exc).__name__)
        raise
    finally:
        atomic_json(directory / "status.json", status)
        if server and server.poll() is None:
            server.terminate()
            server.wait(timeout=10)
        log.close()
    print(json.dumps(status, indent=2))


if __name__ == "__main__":
    main()
