"""Measure legacy transaction-level advisory lock latency on a private test cluster."""

import json
import os
import statistics
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import psycopg
from profile_ingest import corpus
from psycopg import sql

from chronicle.store import Store


def benchmark(root, workers):
    if not root.is_absolute() or not root.is_dir() or root.stat().st_mode & 0o077:
        raise ValueError("A private disposable Unix socket directory is required")
    name = "probe_" + uuid.uuid4().hex
    with psycopg.connect(host=str(root), dbname="postgres", user="postgres", autocommit=True) as db:
        for setting in ["fsync", "synchronous_commit"]:
            if db.execute("SHOW " + setting).fetchone()[0] != "on":
                raise RuntimeError("Durability settings differ")
        db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            from urllib.parse import quote

            store = Store(f"postgresql://postgres@/{name}?host={quote(str(root))}")
            events = corpus()
            batches = [events[i : i + 100] for i in range(0, len(events), 100)]
            query = psycopg.Connection.execute
            locks = []

            def execute(conn, statement, *args, **kwargs):
                start = time.perf_counter()
                result = query(conn, statement, *args, **kwargs)
                if isinstance(statement, str) and "pg_advisory_xact_lock" in statement:
                    locks.append((time.perf_counter() - start) * 1000)
                return result

            with (
                patch.object(psycopg.Connection, "execute", execute),
                ThreadPoolExecutor(workers) as pool,
            ):
                start = time.perf_counter()
                receipts = list(pool.map(lambda batch: store.append(batch, True), batches))
                duration = time.perf_counter() - start
            assert receipts == [[e["event_id"] for e in batch] for batch in batches]
            assert len(locks) == len(batches) and store.stats() == {
                "total": len(events),
                "pending": 0,
            }
            return dict(
                workers=workers,
                events_s=round(len(events) / duration, 2),
                lock_calls=len(locks),
                lock_p50_ms=round(statistics.median(locks), 3),
                lock_max_ms=round(max(locks), 3),
            )
        finally:
            db.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


if __name__ == "__main__":
    for workers in [1, 4]:
        print(
            json.dumps(benchmark(Path(os.environ["CHRONICLE_TEST_PG_SOCKET"]), workers)), flush=True
        )
