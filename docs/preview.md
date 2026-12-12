# Preview verification · Проверка 0.3.0a1

12 December 2026 · Linux x86-64, CPython 3.12.16, SQLite 3.53.1, Btrfs, PostgreSQL 16.2 on a disposable Unix socket. Synthetic data throughout. [Tracking issue](https://github.com/IgorKramar/codex_chronicle/issues/4) · [Roadmap](roadmap.md) · [Older matrix](../ACCEPTANCE_STATUS.md)

## Audit

GitHub HEAD and the [main baseline](https://github.com/IgorKramar/codex_chronicle/commit/b24554048dcef4edf3e3c70bd42ba3cb5efb434b) agree. [master](https://github.com/IgorKramar/codex_chronicle/commit/8ff40b4b8199d5e3ab448cab74f8b49e1863d9e3) was an ancestor 11 commits behind. Both had 18 FIP routes and 30 OpenAPI paths. The original 14 operations gained four extensions. The runtime schema on main matched both published files. The 30 include 11 legacy routes, 18 FIP operations and one additional record resolver. Health and schema discovery sit outside the count. Read-only MCP exposes 13 tools. A separate World Forge host branch had two unmerged changes to export policy and publisher status. No branches merged. No open issues or pull requests were found at intake. Projects visibility was unavailable to the CLI.

Keep the atomic spool, transactional SQLite/PostgreSQL writes, serialized receipt sequence per ledger, independent outbox, predecessor checks and optional publisher. A transaction covers the ledger records and operation response. It cannot cover a remote send or a Notion create. Never assume exactly-once delivery. Database sequence is receipt order. Machine timestamps can disagree. A revision conflict needs an explicit new predecessor. Cached local success reports a previous acknowledgment even after revocation. A fresh request must authenticate again. Large histories still require scans for search, state and checkpoint projections. Bounded output alone does not bound process memory. Authenticated users on a host share a trust boundary. [Threat model](../SECURITY.md).

## Results

| Surface | Evidence and limits |
|---|---|
| Baseline | Locked dependencies, Ruff, format, mypy and FIP compatibility passed. 94 tests passed, three skipped. Two PostgreSQL tests passed separately on the real engine. Socket-only URLs previously became local filenames through urlunsplit. The corrected harness asserts PostgreSQL. |
| Current | 118 passed, one live Notion test skipped. One upstream Starlette TestClient deprecation warning. Real PostgreSQL included. Ruff, formatting, static types and schema compatibility passed. [Commands](../CONTRIBUTING.md) |
| Durability | [Two isolated nodes](../tests/test_reliability.py) exited abruptly after capture, reopened and concurrently sent to the same project over loopback HTTP. Dropped local ACKs and replay yielded two distinct receipts. [Fault suite](../tests/test_fip_mcp_client.py) injects a lost response and checks real HTTP and SDK stdio round trips, ordering and revocation. [Distributed scenario](../tests/test_distributed_e2e.py) uses a real network outage and simulated Notion. |
| Recovery | [SQLite](../tests/test_recovery.py) checked committed WAL data, pending queue, uncertain marker, corrupt snapshot rejection and no overwrite. [PostgreSQL](../scripts/backup_probe.py) used pg_dump and pg_restore to new databases and checked the legacy event, two FIP rows, idempotent ACK and uncertain marker. No production recovery performed. |
| Installation | Offline wheel in an empty environment, local event, context, backup and restore. Upgraded 0.2.0 in place with two pending rows retained. In an isolated Codex CLI 0.166.0 profile the plugin was installed, upgraded, listed as enabled and removed. The CLI warned about helper aliases under the temporary root. No login, trust grant or authenticated model turn. |
| UI | [Chromium 159](../scripts/observatory_browser.py) exercised search, scope, navigation, keyboard, themes, both languages and 375 px width. Snapshot requests were also tested independently. The 300-record window per ledger cannot establish complete history, remote health or backups. |
| Security | Independent Codex review found restoration of sendable queues, pause loss, worktree rebinding, ACK correlation, excluded imports, session key ambiguity and legacy compatibility issues. Regression checks accompany the fixes. pip-audit flagged 31 advisories in two pins. Updated filelock and opentelemetry-api. Recheck the lock before release. detect-secrets 1.5.0 scanned 341 historical and branch blobs in the initial local inventory. Hits included synthetic credentials, example cursors and digests. No confirmed live credential. This is a heuristic scan with incomplete reach beyond fetched commits. |
| External acceptance | [October evidence](../evidence/LIVE_E2E_2026-10-19.md) supersedes the older blocked assessment for that historical synthetic run only. Real Codex, dedicated Notion, Windows, WSL, Docker deployment, hosted CI and a completed 12-hour soak remain separate gates for this build. |

Run the PostgreSQL tests only against a disposable cluster with create-database rights. Set CHRONICLE_TEST_POSTGRES to its URI. For the standalone restore probe set CHRONICLE_TEST_PG_SOCKET to that cluster's absolute socket directory with a disposable postgres administrator and set CHRONICLE_PROBE_EVIDENCE to a new private path. Put matching PostgreSQL tools on PATH. The probe creates and drops its own databases.

## Measurements

[Raw samples](measurements.json) · [HTTP harness](../scripts/benchmark_http.py) · [Load harness](../scripts/load_probe.py) · [Retrieval](retrieval.md)

Compare the same harness against the original and updated source trees in their locked environments. On Linux set PYTHONPATH to the target src and tests directories, separated by a colon. Run from a private workspace.

```sh
PYTHONPATH=src:tests python scripts/benchmark_http.py
python scripts/load_probe.py
python scripts/retrieval_benchmark.py
python scripts/soak_test.py --directory PRIVATE/new-soak --seconds 43200
```

Loopback HTTP, two projects, 8 session labels, 20 batches of 100, 12 reads per route per run. Median of three run values. CPU and peak RSS include both client and server. Byte counts exclude headers and TLS. Reopen includes a row count. The first pair was followed by two alternating pairs with other tasks on the same host. This is a noisy development measurement.

| Metric | Baseline | Preview |
|---|---:|---:|
| Ingest, events/s | 281.24 | 146.69 |
| Median batch, ms | 167.04 | 318.41 |
| Activity page, ms | 54.51 | 42.97 |
| Literal FIP search, ms | 66.04 | 67.97 |
| CPU seconds | 1.31 | 1.17 |
| Peak RSS, KiB | 76,324 | 76,104 |
| Reopen and count, ms | 0.806 | 0.818 |
| Ingest body bytes | 766,520 | 766,520 |

Preview ingestion ranged from 145 to 728 events/s. Investigate write variability on a dedicated host before setting a target. SQL pagination reduces activity decoding. Search still scans a project. No overall speedup claim.

The separate single-run load probe replayed 25,000 events once across eight synthetic computers. Total insert plus replay took 121.121 and 67.151 seconds. Both databases measured 22,814,720 bytes. In-process capture p95 over 100 samples was 854.010 and 81.946 ms. Subprocess p95 over 25 samples was 352.193 and 462.612 ms. Disk contention and cold starts matter. This simulated history has zero soak hours. The separate short durability run observed 14 events, one outage and one restart without duplicates. A 43,200-second job was submitted against the core reliability checkpoint. No completed 12-hour result is claimed. The harness excludes Notion.

## Выводы

Основная ветка main опережала master на 11 коммитов. Обе содержали 18 операций FIP из 30 HTTP-операций. Старая цифра 14 предшествовала расширению API. Изменения отдельной ветки World Forge не переносились. В исходной версии прошли 94 теста и отдельно два на PostgreSQL. После изменений прошли 118, пропущена живая запись в Notion. Исправлена проверка, при которой тест с адресом локального сокета мог записать данные в SQLite вместо PostgreSQL.

Проверены одновременная отправка с двух узлов, аварийное завершение, потеря подтверждения, повтор, отзыв доступа, восстановление SQLite и PostgreSQL, установка и удаление плагина в Codex, а также интерфейс Chromium. Публикация Notion в автоматических сценариях имитировалась. Октябрьский опыт подтверждает прежнюю сборку. Для новой остаются открытыми авторизованная сессия, изолированный Notion, Windows и WSL, полный длительный прогон и эксплуатация на отдельном сервере.

В таблице показаны медианы трёх запусков по 2 000 событий. Страница последних событий стала открываться быстрее. Скорость записи существенно менялась между запусками, а медиана снизилась. Поиск по-прежнему читает историю проекта. Нагрузочный опыт с 25 тысячами повторов не заменяет 12 часов работы. В короткой проверке сохранились все 14 событий после перезапуска. Время фонового испытания отдельно от этих цифр.
