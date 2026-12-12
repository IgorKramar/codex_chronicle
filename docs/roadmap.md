# Road to 1.0 · План развития

[Phase II · #6](https://github.com/IgorKramar/codex_chronicle/issues/6) · [0.3.0a2](phase2.md) · [Issue #4](https://github.com/IgorKramar/codex_chronicle/issues/4) · [Verification](preview.md) · [Market analysis](landscape.md) · [Сравнение решений](landscape.ru.md)

| Stage and problem | Acceptance and dependencies | Result, evidence and risk |
|---|---|---|
| M0 · Inconsistent source of truth | Establish ancestry and reproduce the locked main baseline | Done for fetched branches. [Audit](preview.md). Recheck future heads. |
| M1 · Ambiguous delivery and cross-project sessions | After M0, replay must be safe and recovery must preserve ACKs | Implemented and [tested](../tests/test_reliability.py). Timeouts and revocation still require explicit handling. |
| M2 · Long histories obscure sources | Preserve contracts, bound output and beat source order on the development corpus | [Measured](retrieval.md). Test unseen projects and misleading titles before adding an index. No automatic task reservations. |
| M3 · Viewing activity required a third party | After M1, inspect real local rows and a synthetic demo in two languages | [Viewer and screenshots](observatory.md). Remote diagnostics, larger histories and a screen-reader review remain open. |
| M4 · Install and upgrade drift | After M1–3, clean wheel, working plugin lifecycle and strict MCP schemas | Local checks passed. [Compatibility](compatibility.md). Next verify real authenticated sessions, desktop, WSL and Windows. |
| M5 · Limited operational evidence | After M4, replay outages, restore both databases, review threats, finish 12h and provider tests | [Results](preview.md). Repeat throughput on quiet hardware, add isolated Notion soak and exercise revocation under load. |
| M6 · Release trust | After M5, verify distribution rights, scans, CI, signed checksums, rollback and supported hosts | Preview only. No package publication or stable tag. Require a maintainer decision on licensing. |

First validate the developer handover on new corpora. Compare lexical search with SQLite FTS and PostgreSQL search under the same authorization and byte constraints. Test temporal and evidence links separately. Consider optional semantic retrieval only after a measured improvement without a privacy regression. Use external tracing adapters for observability rather than storing raw model traces. Defer shell completion, a guided installer, published images and active leases until basic recovery and host coverage are dependable.

## Приоритеты

Исходную версию проверили. В предварительную сборку вошли защита очереди, сводка с источниками, локальный интерфейс и восстановление. Подтверждена установка в Linux. Дальше нужны новые наборы вопросов, проверка чтения с экрана, удалённая диагностика, испытания Codex и Notion в отдельном окружении, Windows и WSL, длительный прогон и повторные измерения на свободной машине. До выпуска проверь права на распространение, результаты CI и откат. Семантический поиск имеет смысл только при измеримом выигрыше без ущерба приватности. Принудительное распределение работы не входит в эту версию.
