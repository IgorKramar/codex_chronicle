"""Loopback HTTP benchmark. Run with dev dependencies on Linux."""

import json
import resource
import statistics
import tempfile
import time
from pathlib import Path

import httpx
from conftest import event, grant, serve

from chronicle.collector import create_app
from chronicle.store import Store


def benchmark(root):
    db = root / "collector.db"
    app = create_app(db, [grant("synthetic", ["read", "write"], "machine")])
    data = [
        event({"computer_id": "machine"}, session=f"w{i % 8}", project=f"p{1 + i % 2}")
        for i in range(2000)
    ]
    traffic = 0
    latency = []
    with (
        serve(app) as url,
        httpx.Client(
            base_url=url, headers={"Authorization": "Bearer synthetic"}, timeout=30, trust_env=False
        ) as client,
    ):
        start = time.perf_counter()
        for i in range(0, len(data), 100):
            t = time.perf_counter()
            res = client.post("/v1/events", json={"events": data[i : i + 100]})
            assert len(res.raise_for_status().json()["accepted"]) == 100
            traffic += len(res.request.content) + len(res.content)
            latency.append(time.perf_counter() - t)
        elapsed = time.perf_counter() - start
        reads: dict[str, list[float]] = {}
        for path in [
            "/v1/activity?after=1900&limit=10",
            "/v1/memory/search?project_id=p1&query=SessionStart&limit=10",
        ]:
            samples = reads[path] = []
            for _ in range(12):
                t = time.perf_counter()
                page = client.get(path).raise_for_status().json()
                assert len(page.get("events", page.get("data", {}).get("items", []))) == 10
                samples.append(time.perf_counter() - t)
    t = time.perf_counter()
    assert Store(db).stats()["total"] == len(data)
    return dict(
        events=len(data),
        http_body_bytes=traffic,
        ingest_per_s=round(len(data) / elapsed, 2),
        batch_p50_ms=round(statistics.median(latency) * 1000, 3),
        get_p50_ms={k: round(statistics.median(v) * 1000, 3) for k, v in reads.items()},
        reopen_count_ms=round((time.perf_counter() - t) * 1000, 3),
        cpu_s=round(time.process_time(), 2),
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        db_bytes=db.stat().st_size,
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        print(json.dumps(benchmark(Path(d)), indent=2))
