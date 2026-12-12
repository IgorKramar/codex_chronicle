"""Small labelled lexical retrieval probe. No credentials, real data or network."""

import argparse
import json
import statistics
import tempfile
import time
from pathlib import Path

from chronicle.memory_service import MemoryService, record_base
from chronicle.store import Store

# Task, title and relevant answer. Each query has one gold primary source.
CASES = (
    ("sqlite lock", "SQLite lock recovery", "Bound the writer wait and retry the transaction."),
    ("replay cursor", "Replay cursor checkpoints", "Save the last confirmed sequence."),
    ("slow hooks", "Slow hooks", "Move metadata collection to the worker."),
    ("collector outage", "Collector outage", "Persist unsent operations and retry."),
    ("backup restore", "Backup and restore", "Verify integrity before switching databases."),
    ("clock drift", "Clock drift", "Use receipt order within one ledger."),
    ("agent permissions", "Agent permissions", "Read grants do not authorize writes."),
    ("schema upgrade", "Schema upgrade", "Check existing clients with frozen examples."),
    ("отзыв доступа", "Отзыв доступа", "Перечитать полномочия при следующем запросе."),
    ("сбой сети", "Сбой сети", "Повторить отправку после восстановления связи."),
    ("проверка тестов", "Проверка тестов", "Учесть только завершённый процесс."),
    ("поиск решений", "Поиск решений", "Проверить актуальную редакцию."),
)
ACTOR = {
    "agent_id": "bench",
    "principal_id": "bench",
    "scopes": ["read", "write"],
    "allow_content": True,
    "projects": ["lab", "other"],
}


def seed(service, misleading_titles=False):
    def base(key, project):
        return record_base(
            key, project, key, "2026-01-01T00:00:00Z", "bench", "sim", "agent_reported"
        )

    for i, (query, title, answer) in enumerate(CASES):
        for project in ("lab", "other"):
            eid = f"{project}-e{i}"
            event = dict(
                base(eid, project),
                event_id=eid,
                event_type="research",
                category="experiment",
                status="completed",
                summary="Synthetic research",
                knowledge=[],
                test_results=[],
            )
            # Vary source position independently of ranking. Five incidental mentions.
            for j in range(6):
                relevant = i % 6 == j
                key = f"{project}-gold{i}" if relevant else f"{project}-note{i}-{j}"
                headline = title if relevant else f"Meeting {j}"
                body = answer if relevant else f"Agenda included {query}. No findings."
                if misleading_titles:
                    headline = "Follow-up" if relevant else title
                    body = f"{query} — {answer}" if relevant else "Agenda item. No findings."
                event["knowledge"].append(
                    dict(
                        base(key, project),
                        knowledge_id=key,
                        category="implementation",
                        title=headline,
                        text=body,
                        source_event_ids=[eid],
                    )
                )
            service.execute("append_event", {"record": event, "idempotency_key": eid}, ACTOR)


def search(service, query):
    data = service.execute(
        "search_knowledge", {"query": query, "project_id": "lab", "limit": 3}, ACTOR
    )["data"]
    return [r["record_id"] for r in data["items"]]


def ranked(service, query):
    from chronicle.retrieval import service_context

    packet = service_context(service, ACTOR, "lab", task=query)
    return [r["source"] for r in packet["items"][:3]]


def measure(service, method, repeats):
    times, reciprocal = [], []
    for _ in range(repeats):
        for i, (query, _, _) in enumerate(CASES):
            start = time.perf_counter()
            ids = method(service, query)
            times.append((time.perf_counter() - start) * 1000)
            assert all(key.startswith("lab-") for key in ids)
            gold = f"lab-gold{i}"
            reciprocal.append(1 / (1 + ids.index(gold)) if gold in ids else 0)
    return {
        "queries": len(CASES),
        "samples": len(times),
        "hit_at_1": statistics.mean(v == 1 for v in reciprocal),
        "hit_at_3": statistics.mean(v > 0 for v in reciprocal),
        "mrr_at_3": statistics.mean(reciprocal),
        "median_ms": round(statistics.median(times), 3),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--misleading-titles", action="store_true")
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("repeats must be positive")
    with tempfile.TemporaryDirectory() as root:
        service = MemoryService(Store(Path(root) / "lab.db"))
        seed(service, args.misleading_titles)
        methods = [search] if args.baseline else [search, ranked]
        print(
            json.dumps({m.__name__: measure(service, m, args.repeats) for m in methods}, indent=2)
        )


if __name__ == "__main__":
    main()
