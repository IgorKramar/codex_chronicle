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
2. Open **Projects**, select Atlas, then **Knowledge**. Both accepted choices for ADR-07 have a conflict marker. Open one to read its source ID, provenance, rationale and recorded alternatives. The marker compares active choices under the same decision ID in the recent MemoryReport snapshot. It cannot resolve the dispute. FIP revisions link through supersedes and source IDs when the target is on the page. Search by source ID to find another page.
3. In **Agents**, open a recent session and choose **Timeline for session** to follow its checkpoints and state transitions across pages. A closed session has no implied success. A stale session has lacked a recent source observation. The latest explicit FIP session revision takes precedence over inferred activity.
4. Press **/** to search the current Knowledge or Timeline view. From other sections it opens Timeline. Filter by project, type, provenance and UTC event dates, including both endpoints. All search terms must occur in the redacted projection, ignoring case. Detail fields end at 800 characters and titles at 240. A match can appear in the detail panel. Group each page by UTC day or agent. Tab moves focus, Enter activates a row and Escape closes details.
5. **System** reads local metadata only. Connection is the last recorded sync attempt. Queue age starts at local receipt. Only unsent events eligible for export to a configured collector count as pending. Unknown backup and remote queue states stay unmeasured. The panel shows the most recently recorded integration status. Chronicle does not infer a history of outages from a single error code.

## Privacy and limits

The server binds only to 127.0.0.1, with an ephemeral port unless `--port` is set. Each launch generates a fresh access key. The page removes the fragment from browser history on load and sends the key in an Authorization header. Keep the link and terminal output private. Never publish or forward the port. Close the tab when done. Stopping the server cannot erase what the browser has already displayed.

Use `--project ID` to restrict the SQLite query **before** sending data to the browser. The on-screen selector narrows a history request on the server. Outside Timeline and Knowledge it filters the recent overview in the browser. The private link always grants the full launch scope. System diagnostics are device-wide unless scoped at launch. Local mode excludes projects marked `exclude`. Fields such as credentials, environment variables, remote URLs, paths from worker metadata and raw tool output are outside the projection. Report text can still contain sensitive information. Treat all records as untrusted data.

## Browse older records

Overview, Projects, Agents and conflict hints summarize up to 300 recent receipts per ledger. The interface flags partial coverage. Counts describe this window, including the last-hour chart. An empty view cannot establish that an agent is idle. Use **Timeline** or **Knowledge** for older receipts. If more than 500 project IDs exist, enter the exact ID below the filters to search beyond the picker.

**Next** requests another page on demand. **Previous** remembers up to twelve pages in the tab. **Refresh** starts a fresh traversal including new arrivals. Changing the filters or order also takes a new snapshot. The browser cancels obsolete queries and ignores late replies. Each request checks at most 512 eligible candidates and returns up to 50 matches. Sparse searches advance through up to eight empty batches automatically. **Continue scan** means unexamined receipts remain. Search time grows with the rows examined.

The private viewer sends search terms in a JSON body to read-only `POST /history`, keeping them out of URLs. This internal browser route does not change Collector REST or FIP. Each request opens one read transaction. The first request pins a maximum receipt sequence per ledger in that transaction. Continuations seek by remaining sequence range in either direction. A merge compares receipt times at the heads of both streams, with ledger and sequence as tie-breakers. Each ledger retains its own commit order even if clocks move backwards. There is no global causal order. The displayed time and date filters use the event's source clock. Open details for the receipt time, ledger and immutable source ID.

Concurrent appends cannot displace or repeat an existing receipt during traversal. A purge can remove history, so a cursor is never a backup. Short opaque cursors bind the SQLite file identity, scope, exclusions and filters. The server keeps 256 cursor entries in memory. An invalid, evicted or restarted cursor requires a fresh traversal. A read failure reveals no file path or database contents. Check file access and integrity and press **Refresh**.

## Browser verification

From a source checkout with Chronicle installed, install Playwright separately in a test environment and run:

```sh
python -m pip install playwright
python -m playwright install chromium
python scripts/observatory_browser.py
```

The test launches sandboxed Chromium, regenerates both screenshots using disposable records, appends 610 synthetic receipts and exercises history navigation, search past the overview, sorting and a failed request followed by a retry. Set `OBS_BROWSER` to use an existing compatible Chromium test binary. The normal viewer only requires Python and a modern browser.

## Обзор журнала

Запусти `chronicle observe --demo` и открой в браузере всю ссылку из терминала. Для перехода на русский нажми «Русский». Временная база содержит три вымышленных проекта и шесть сессий. Демо не читает твои настройки и не обращается к внешним системам. Ctrl+C останавливает сервер и при штатном завершении удаляет демо.

Команда `chronicle observe` читает локальный журнал. Если он пуст, после установки и подтверждения доверия к обработчикам начни новую сессию. При остановленном обработчике очереди выполни в другом терминале `chronicle agent --once`. Обработчик учитывает уже заданные параметры экспорта. Нажми «Обновить» в интерфейсе. Если перезагрузил вкладку, снова открой ссылку из терминала.

- В «Обзоре» показаны записи за последний час по минутам. Одна операция FIP может оставить несколько записей. Частота событий не показывает продуктивность.
- В «Проектах» открой Atlas и перейди в «Знания». У двух принятых решений с номером ADR-07 разные варианты. Метка противоречия подсказывает, что нужно сверить источники. Для записей FIP доступны связи между видимыми версиями и источниками.
- В «Агентах» выбери недавнюю сессию и нажми «Хронология сессии». В ней доступны контрольные точки, отчёты и переходы между состояниями. Закрытие сессии не подтверждает успех. Отсутствие свежих событий не доказывает сбой. Для сессий FIP приоритет имеет последняя явная версия.
- Нажми **/** для поиска в знаниях или хронологии. Можно отобрать записи по проекту, типу, происхождению и датам события по UTC, включая обе границы. Все введённые слова должны встретиться в видимых полях. Регистр не учитывается. Группировка по дню UTC или агенту действует на текущей странице. Tab перемещает фокус, Enter открывает запись, Escape закрывает её.
- В «Системе» видны последняя попытка связи, местная очередь разрешённого экспорта и время ожидания. По последней ошибке нельзя восстановить историю сбоев. Данные об удалённой очереди и резервных копиях недоступны.

Сервер доступен только на этом компьютере. Ссылка содержит временный ключ. Не пересылай её, не публикуй порт и закрой вкладку после работы. Для ограничения данных до отправки в браузер задай `chronicle observe --project atlas`. В хронологии и знаниях выбранный проект ограничивает запрос к серверу. В других разделах браузер фильтрует недавние записи. Сама ссылка даёт доступ ко всей области, разрешённой при запуске. Локальный режим пропускает исключённые проекты. Явное открытие файла через `--database ./collector.db` использует права владельца файла, без проверки разрешений Collector и без настроек локального обработчика. Для делегированного доступа используй REST или MCP.

Обзор, сводки по проектам и агентам, счётчики и метки противоречий учитывают до 300 последних поступлений из каждого журнала. Если показана только часть данных, появляется предупреждение. Отсутствие записей не доказывает, что агент бездействует. Открой «Хронологию» или «Знания», чтобы проверить более раннюю историю. Если проектов больше 500, под фильтрами можно ввести точный код проекта. Поиск проверяет очищенные поля. Подробности сокращаются до 800 символов в каждом поле, заголовок — до 240. Текст отчёта может содержать личные данные и недостоверные инструкции.

«Далее» загружает следующую страницу. «Назад» возвращает на одну из двенадцати предыдущих страниц. «Обновить», смена фильтров или порядка создают новый снимок с учётом свежих поступлений. Один запрос проверяет до 512 допустимых записей и возвращает до 50 совпадений. При редких совпадениях браузер автоматически проверяет до восьми частей журнала подряд. Кнопка «Продолжить поиск» означает, что ещё остались непроверенные записи.

В начале просмотра сервер фиксирует границы обоих журналов в одной транзакции SQLite. Дальше он выбирает записи по номеру поступления в каждом журнале и сопоставляет время приёма двух очередных записей. Новые записи не сдвигают уже открытые страницы и не приводят к повторам. Единого порядка между журналами нет. Время события берётся у источника и может расходиться между машинами. В подробностях видны время поступления, журнал и идентификатор источника.

Сервер хранит в памяти до 256 указателей на страницы. Они действуют только для исходного файла, области доступа и фильтров. Очистка данных может удалить старые записи. Если чтение прервалось, проверь доступность и целостность файла и нажми «Обновить». Команды для проверки интерфейса приведены выше в разделе Browser verification.
