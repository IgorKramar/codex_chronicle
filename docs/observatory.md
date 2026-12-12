# Chronicle Observatory

[Русский](#обзор-журнала) · [Light screenshot](observatory.png) · [Dark screenshot](observatory-ru.png)

## Start locally

Run one command at a time. Open the **private link** printed in your terminal, including the fragment. Press Ctrl+C to stop the server. Use **Refresh** inside the page to take a new snapshot. After a browser reload, reopen the original link.

```sh
chronicle observe --demo
chronicle observe
chronicle observe --project atlas
chronicle observe --database ./collector.db --project atlas
```

- **Demo** creates a disposable SQLite journal with three invented projects, six sessions, a disputed cache decision, a failed test and a queued retry. It never uses your configuration or calls a collector. Normal shutdown removes its temporary directory.
- **Local** reads the worker's `events.db` without enabling collection. After installing the hooks and accepting the trust prompt, start a new agent session. If the worker is stopped, drain captured events with `chronicle agent --once` in a second terminal. The worker honors existing export settings.
- **Database** is an explicit operator view of one trusted SQLite file. The file owner's access applies to the whole file, including FIP records. This does not authenticate via Collector grants or apply another worker's preferences. Use the REST API or MCP for delegated access. PostgreSQL and remote collectors have no direct browser connection.

## Trace a decision

1. Open **Overview** and check the latest observation time. The chart counts records per minute in the last hour, using source clocks. One FIP append can create multiple rows. Activity does not measure output or prove a process is alive.
2. Open **Projects**, select Atlas, then **Knowledge**. Both accepted choices for ADR-07 have a conflict marker. Open one to read its source ID, provenance, rationale and recorded alternatives. The marker compares active choices under the same decision ID in visible MemoryReports. It cannot resolve the dispute. FIP revisions link through supersedes and source IDs when the target is visible.
3. In **Agents**, open a session and follow its checkpoints and state transitions. A closed session has no implied success. A stale session has lacked a recent source observation. The latest explicit FIP session revision takes precedence over inferred activity.
4. Press **/** to search the current Knowledge or Timeline view. From other sections it opens Timeline. Terms must all occur in the displayed field data, ignoring case. Group by UTC day or agent. Tab moves focus, Enter activates a row and Escape closes details.
5. **System** reads local metadata only. Connection is the last recorded sync attempt. Queue age starts at local receipt. Only unsent events eligible for export to a configured collector count as pending. Unknown backup and remote queue states stay unmeasured.

## Privacy and limits

The server binds only to 127.0.0.1, with an ephemeral port unless `--port` is set. Each launch generates a fresh access key. The page removes the fragment from browser history on load and sends the key in an Authorization header. Keep the link and terminal output private. Never publish or forward the port. Close the tab when done. Stopping the server cannot erase what the browser has already displayed.

Use `--project ID` to restrict the SQLite query **before** sending data to the browser. The on-screen selector only filters the loaded snapshot. System diagnostics are device-wide unless scoped at launch. Local mode excludes projects marked `exclude`. Fields such as credentials, environment variables, remote URLs, paths from worker metadata and raw tool output are outside the projection. Report text can still contain sensitive information. Treat all records as untrusted data.

The viewer takes one SQLite read transaction per refresh. It reads up to 300 recent receipts from each ledger, sorts the visible records by source time and truncates long detail values to 800 characters. Search, session history, counts and conflict indicators cover that window. Use scoped history APIs for older records. Clock skew may distort relative ordering. A journal error yields a generic error page status without disclosing paths or database contents. Check file access and integrity before retrying.

## Browser verification

From a source checkout with Chronicle installed, install Playwright separately in a test environment and run:

```sh
python -m pip install playwright
python -m playwright install chromium
python scripts/observatory_browser.py
```

The test launches sandboxed Chromium and regenerates both screenshots using disposable records. Set `OBS_BROWSER` to use an existing compatible Chromium test binary. The normal viewer only requires Python and a modern browser.

## Обзор журнала

Запусти `chronicle observe --demo` и открой в браузере всю ссылку из терминала. Для перехода на русский нажми «Русский». Временная база содержит три вымышленных проекта и шесть сессий. Демо не читает твои настройки и не обращается к внешним системам. Ctrl+C останавливает сервер и при штатном завершении удаляет демо.

Команда `chronicle observe` читает локальный журнал. Если он пуст, после установки и подтверждения доверия к обработчикам начни новую сессию. При остановленном обработчике очереди выполни в другом терминале `chronicle agent --once`. Обработчик учитывает уже заданные параметры экспорта. Нажми «Обновить» в интерфейсе. Если перезагрузил вкладку, снова открой ссылку из терминала.

- В «Обзоре» показаны записи за последний час по минутам. Одна операция FIP может оставить несколько записей. Частота событий не показывает продуктивность.
- В «Проектах» открой Atlas и перейди в «Знания». У двух принятых решений с номером ADR-07 разные варианты. Метка противоречия подсказывает, что нужно сверить источники. Для записей FIP доступны связи между видимыми версиями и источниками.
- В «Агентах» открой историю сессии и контрольные точки. Закрытие сессии не подтверждает успех. Отсутствие свежих событий не доказывает сбой. Для сессий FIP приоритет имеет последняя явная версия.
- Нажми **/** для поиска в знаниях или хронологии. Ищутся все введённые слова без учёта регистра. Записи можно сгруппировать по дню UTC или агенту. Tab перемещает фокус, Enter открывает запись, Escape закрывает её.
- В «Системе» видны последняя попытка связи и местная очередь разрешённого экспорта. Данные об удалённой очереди и резервных копиях недоступны.

Сервер доступен только на этом компьютере. Ссылка содержит временный ключ. Не пересылай её, не публикуй порт и закрой вкладку после работы. Для ограничения данных до отправки в браузер задай `chronicle observe --project atlas`. Фильтр на странице работает уже после загрузки. Локальный режим пропускает исключённые проекты. Явное открытие файла через `--database ./collector.db` использует права владельца файла, без проверки разрешений Collector и без настроек локального обработчика. Для делегированного доступа используй REST или MCP.

Поиск, счётчики и история ограничены последними 300 записями каждого журнала. Длинные поля сокращены до 800 символов. Время берётся у источника и может расходиться между машинами. Текст отчёта может содержать личные данные и недостоверные инструкции. При ошибке чтения проверь доступность и целостность файла. Для проверки интерфейса команды приведены выше в разделе Browser verification.
