# Collector profiling · 12 December 2026

[Samples](phase2-samples.json) · [Storage decision](adr/0008-collector-wal.md) · [Original experiment](preview.md)

The earlier 281 versus 147 events/s result did not repeat. The original harness, unchanged, gave median 1,236 and 1,214 events/s across three runs per revision. The earlier measurements lack per-request timing and host pressure. They cannot establish a historical root cause. Neither branch computed context or invoked Observatory, Notion or FIP projections on this route. Scope checks, digest lookup and indexes were present on both. The preview added validation of identifiers, field types and test claims.

## Paired Linux experiment

CPython 3.12.16, SQLite 3.53.1, x86-64, 20 logical CPUs, 31 GiB RAM, Btrfs, shared workstation, same preview development environment. A fresh interpreter and private file per run. One warm health read, 2,000 deterministic SessionStart events, eight session labels, two projects, 20 batches of 100 via real loopback HTTP. Four runs per build per worker count, interleaved. The SHA-256 of the entire corpus matches in all 24 runs. A is main b245540, B is preview fa53c80, C is the new ingestion implementation. These samples cover the ingestion change before final packaging. They exclude UI rendering and remote transport.

| Build | Workers | Events/s | Batch p50 / p95 / p99 ms | CPU s | Peak KiB | Write MiB | Drain s | Reopen ms |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| A | 1 | 1102 | 85 / 104 / 133 | 0.29 | 73278 | 10.75 | 1.82 | 0.78 |
| B | 1 | 1116 | 86 / 108 / 112 | 0.32 | 73212 | 10.70 | 1.79 | 0.79 |
| C | 1 | 1637 | 60 / 66 / 72 | 0.20 | 73080 | 5.03 | 1.22 | 0.73 |
| A | 4 | 3691 | 90 / 169 / 234 | 0.27 | 75484 | 5.00 | 0.54 | 0.75 |
| B | 4 | 3338 | 97 / 172 / 201 | 0.28 | 75408 | 5.23 | 0.60 | 0.99 |
| C | 4 | 5527 | 59 / 93 / 96 | 0.19 | 75178 | 5.12 | 0.36 | 0.72 |

Medians of run values. Nearest-rank p99 is the slowest of only 20 batches. CPU, memory and kernel I/O counters cover both ends. Write bytes include shutdown. Reopen includes a row count. The offered backlog drains from 20 requests to zero. All responses matched expected IDs, no failures or pending rows. This is a finite burst, with no external queue or claim about sustained overload. Median host-wide I/O pressure during four-worker B and C runs was 28 and 11 ms respectively. Background load varied. Do not extrapolate these numbers to dedicated hardware.

## Attribution and trade-offs

Each request still has one transaction, one INSERT and one digest SELECT per event. Single-worker B spent 496 ms committing and 216 ms closing connections per run. C spent 213 and 0.6 ms. Keeping an idle handle alone on B cut closing time to under a millisecond in three sequential runs. The WAL stayed present between requests. Validation time fell from 182 to 89 ms when unchanged inputs stopped going through the same validator twice. Inputs changed by sanitization are still revalidated. Neither relaxation of FULL nor batching across requests was needed.

Before serializing same-instance writers, median four-worker p99 rose from 243 to 342 ms in one series. The first INSERT included SQLite lock acquisition and occasionally stalled. In the final series that operation took 5.7 ms in aggregate across C's twenty batches versus 784 ms for B. C instead spent a cumulative 246 ms waiting for the application lock. Time inside SQL is an upper bound on lock wait. Overlapping thread durations cannot be added to wall time. Other processes and the native FIP path remain separate.

PostgreSQL 16.2 on a disposable Unix socket used fsync and synchronous_commit. Two direct Store runs per configuration in B,C,C,B order measured 20 advisory lock calls each. Median per-run lock-call latency was 0.24–0.30 ms with one writer and 83–101 ms with four. This includes a round trip. Serial commit order prevents a high cursor skipping a late transaction. No PostgreSQL locking change. No throughput conclusion from two runs.

## Reproduce

Use the same locked environment for every tree. Set TMPDIR to private disk storage and unset Notion configuration. From the current checkout point SRC at the source directory of an isolated archive of each revision. Always use the current tests directory for the lifespan-enabled harness. Repeat A B C C B A B C A A C B with each worker count.

```sh
PYTHONPATH="$SRC:$PWD/tests" python scripts/profile_ingest.py --workers 1
PYTHONPATH="$SRC:$PWD/tests" python scripts/profile_ingest.py --workers 4
PYTHONPATH="$SRC:$PWD/tests" python scripts/benchmark_http.py
```

For the anchor-only control add `--anchor` to B. For direct PostgreSQL profiling set CHRONICLE_TEST_PG_SOCKET to an absolute private test socket directory and run `scripts/profile_postgres.py` with the same PYTHONPATH. It creates and drops its own databases. The raw comparison includes intermediate runs for attribution. The anchor-only and queue-comparison series are exploratory. Use the sqlite series for final metrics.

## Вывод

Повторный опыт не подтвердил двукратного замедления. В исходных данных нет сведений о времени ожидания диска. В новом опыте сократились затраты на повторную проверку неизменённых событий, закрытие журнала SQLite и ожидание конкурирующих записей. Сохранены полная синхронизация, транзакции и проверка прав. На общем компьютере результаты меняются вместе с нагрузкой. Значения из таблицы относятся к коротким сериям с синтетическими событиями.
