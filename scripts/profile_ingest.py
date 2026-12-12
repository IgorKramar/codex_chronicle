"""Profile one disposable Linux loopback run. See docs/performance.md for pairing."""

import argparse
import hashlib
import json
import math
import os
import resource
import sqlite3
import tempfile
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import httpx
from conftest import event, grant, serve

from chronicle import collector, store

clock = time.perf_counter


def metrics():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    fields = dict(line.split(": ") for line in Path("/proc/self/io").read_text().splitlines())
    return dict(
        cpu_s=time.process_time(),
        write_bytes=int(fields["write_bytes"]),
        read_bytes=int(fields["read_bytes"]),
        switches=usage.ru_nvcsw,
        io_pressure_us=int(
            Path("/proc/pressure/io").read_text().splitlines()[0].split("total=")[1]
        ),
    )


def corpus():
    base = event({"computer_id": "machine"})
    data = []
    for i in range(2000):
        pid = f"p{1 + i % 2}"
        data.append(
            dict(
                base,
                event_id=str(uuid.UUID(int=i + 1)),
                session_id=f"w{i % 8}",
                project_id=pid,
                project={"name": pid, "remote": "example.com/team/" + pid},
                occurred_at="2026-01-01T00:00:00+00:00",
            )
        )
    return data


def run(root, workers, anchor):
    path = root / "bench.db"
    if any(os.getenv(name) for name in ("NOTION_PARENT_PAGE_ID", "NOTION_PARENT")):
        raise RuntimeError("Run without Notion configuration")
    app = collector.create_app(path, [grant("synthetic", ["read", "write"], "machine")])
    data = corpus()
    batches = [data[i : i + 100] for i in range(0, len(data), 100)]
    samples = []

    def measure(name, fn, *args, **kwargs):
        t = clock()
        try:
            return fn(*args, **kwargs)
        finally:
            samples.append((name, clock() - t))

    class Profile(sqlite3.Connection):
        def execute(self, sql, *args, **kwargs):
            key = sql.split()[0].lower()
            if key == "insert" and not self.in_transaction:
                key = "first_insert"
            return measure(key, super().execute, sql, *args, **kwargs)

        def commit(self):
            return measure("commit", super().commit)

        def close(self):
            return measure("close", super().close)

    if hasattr(app.state.store, "_writer"):
        writer = app.state.store._writer

        class TimedLock:
            def __enter__(self):
                return measure("writer_wait", writer.acquire)

            def __exit__(self, *_):
                writer.release()

        app.state.store._writer = TimedLock()

    connect = sqlite3.connect
    validate = store.validate_event

    def check(e):
        return measure("validate", validate, e)

    initial = metrics()
    with ExitStack() as stack:
        url = stack.enter_context(serve(app, lifespan="on"))
        if anchor:
            idle = connect(path)
            stack.callback(idle.close)
            idle.execute("SELECT count(*) FROM events").fetchone()
        client = stack.enter_context(
            httpx.Client(
                base_url=url,
                headers={"Authorization": "Bearer synthetic"},
                timeout=45,
                trust_env=False,
            )
        )
        client.get("/healthz").raise_for_status()

        def send(batch):
            t = clock()
            reply = client.post("/v1/events", json={"events": batch})
            ok = reply.is_success and reply.json()["accepted"] == [e["event_id"] for e in batch]
            return clock() - t, ok

        stack.enter_context(
            patch.object(
                sqlite3,
                "connect",
                lambda *a, **kw: measure("connect", connect, *a, factory=Profile, **kw),
            )
        )
        for module in (collector, store):
            if hasattr(module, "validate_event"):
                stack.enter_context(patch.object(module, "validate_event", check))
        start = metrics()
        t = clock()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            result = list(pool.map(send, batches))
        seconds = clock() - t
        diff = {k: round(v - start[k], 4) for k, v in metrics().items()}
        times = sorted(x[0] for x in result)
        counts = Counter(k for k, _ in samples)
        costs = {k: round(sum(s for key, s in samples if key == k) * 1000, 3) for k in counts}
        wal = Path(str(path) + "-wal")
        size = wal.stat().st_size if wal.exists() else 0
    through_shutdown = metrics()["write_bytes"] - initial["write_bytes"]
    t = clock()
    stats = store.Store(path).stats()
    reopen_ms = round((clock() - t) * 1000, 3)
    assert stats["total"] == len(data) and all(ok for _, ok in result), result
    return dict(
        workers=workers,
        anchor=anchor,
        sha256=hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(),
        events_s=round(len(data) / seconds, 2),
        batch_ms=[
            round(times[math.ceil(q * len(times)) - 1] * 1000, 2) for q in (0.50, 0.95, 0.99)
        ],
        errors=sum(not ok for _, ok in result),
        drain_s=round(seconds, 3),
        reopen_ms=reopen_ms,
        peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        load=os.getloadavg()[0],
        wal_bytes=size,
        total_write_bytes=through_shutdown,
        pending=stats["pending"],
        calls=counts,
        wall_ms=costs,
        **diff,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, choices=[1, 4], default=1)
    parser.add_argument("--anchor", action="store_true")
    a = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        print(json.dumps(run(Path(d), a.workers, a.anchor)))
