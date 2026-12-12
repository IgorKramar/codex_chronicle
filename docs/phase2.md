# Chronicle 0.3.0a2 · engineering preview

[Phase II tracker](https://github.com/IgorKramar/codex_chronicle/issues/6) · [Earlier baseline](preview.md) · [Measurements](performance.md) · [Rights](rights.md)

## What changed

- [Collector](adr/0008-collector-wal.md) keeps the SQLite WAL available across requests, validates unchanged events once and queues local writers. Acknowledgment still follows commit. The original twofold slowdown did not reproduce. See paired measurements and their limitations before setting capacity targets.
- [Timeline and Knowledge](observatory.md) can traverse both local journals beyond 300 records. Search operates on visible fields. Overview, sessions and conflict summaries remain bounded. Remote health and backup state require independent telemetry.
- [Cognitome](integrations/COGNITOME_HANDOFF.md) can use a separate opted-in read feed. An independent client verified the contract. [Conductor](integrations/CONDUCTOR_HANDOFF.md) has a proposed producer profile. Neither application is required or claimed as connected. [WORLD FORGE](integrations/WORLD_FORGE_HANDOFF.md) includes an optional Ludoscope 0.7.0 adapter test. The additional route brings the HTTP total to 31. FIP v1 remains at 18 operations.
- [Held-out retrieval](retrieval.md) covers 36 queries. The primary source ranks first on 21 of 30 answerable cases. Recall@3 is 0.85, MRR@5 is 0.80 and nDCG@5 is 0.8137. Five of six unanswerable cases had no match. Lexical overlap still produces a false hit.
- [CLI lifecycle](codex-acceptance.md) and [dedicated publisher probe](NOTION_SETUP.md) require separate owner-authorized environments. Connector CRUD, synthetic hooks and simulated 429 responses are separate from live provider acceptance. Desktop, WSL and sustained multi-host operation remain unverified.

## Branch policy

At inspection main was the GitHub default at b245540. The merge base with master was master itself at 8ff40b4. The left/right difference was 0 unique on master and 11 unique on main. The public branch API reported both unprotected. Neither the host integration branch nor old fix branches were changed. CLI branch listings cannot identify all remote work in progress.

Keep main canonical. Review the first preview PR, then the incremental Phase II PR based on it. If the base changes, compare trees and replay reviewed changes on a new branch as needed. Verify CI, checkout links, release scripts and external consumers against main before choosing any new protection or legacy ref policy. Do not run the historical master-only publisher. Keep master and history intact. Changing protection, merging or tagging requires a separate owner decision.

## Soak protocol

The earlier 12-hour process targets d2dc576129557ad4ab11273f8ace8df2e6b20eff. Its result cannot certify this version. Use a separate clean checkout of the exact candidate and a new private disk-backed directory. Check host capacity first. From the checkout with the locked development dependencies run

```sh
PYTHONPATH="$PWD/src" python scripts/soak_test.py --directory "$PRIVATE/new-soak" --seconds 43200 --interval 60
```

Set PRIVATE to a private absolute path before running. The updated loopback probe records the source revision, delivery time, pending count, client and Collector RSS on Linux, logical bytes and elapsed throughput. Inspect samples.jsonl by restart segment and compare equivalent normal cycles for growth, tail latency and drift. The cadence includes sleep and is not saturation throughput. The rate-limited synthetic FIP sender uses separate durable outboxes and a second client for replay. Every twentieth cycle alternates abrupt termination and orderly shutdown of its own Collector. The probe requires the same clean sources, at least 576 samples and 29 outage checks over the full 12 hours, exact ordered IDs, drained queues, replayed receipts, a healthy ledger and matching summary count. An error aborts the run. Review trends separately. This does not cover power loss, long model turns, physical hosts, Notion or Desktop.

## Результаты и ограничения

В этой предварительной версии ускорена запись в SQLite, добавлено чтение ранней истории и проверена передача новых редакций независимому клиенту. Вызовы FIP v1 сохранены. [Оценка поиска](retrieval.ru.md) отделена от примеров, на которых разрабатывалось ранжирование. Общая сводка Observatory по-прежнему ограничена последними 300 записями каждого журнала. Полный цикл Codex с авторизацией, отдельная интеграция Notion и испытание окончательной сборки в течение 12 часов остаются условиями выпуска. Ни один пакет не опубликован.
