# Security and privacy · Безопасность и приватность

For a sensitive report use private vulnerability reporting on GitHub if available, or request a private channel from the maintainer without disclosing details. Include version, affected boundary and a minimal synthetic reproduction. Never attach credentials, raw journals, session transcripts, private URLs or working configuration. This preview has no guaranteed response time.

| Boundary | Control | Remaining risk and action |
|---|---|---|
| Other local users | Private directories, separate OS identities and homes, loopback viewer with a random in-memory capability and origin checks | Disk and backups are plaintext. Use restrictive permissions and encrypted storage. The owner of a SQLite file can read all its projects. Never forward the viewer port or share its terminal link. |
| Capture and reports | Hook fields are allowlisted. Prompts, source files and stdout are outside automatic capture. Reports are explicit. Redaction covers common secret patterns | Filenames, branches, identifiers, report text and paths can still identify people or contain secrets. Exclude sensitive paths before capture. Never enter secrets in reports. |
| Unauthorized agents | Hashed grants reloaded per request, separate read/write, project, computer, decide, verify and revise permissions | One trust domain per Collector. Avoid wildcard grants. Revoke a grant and check a new request. An in-flight operation may finish. Use TLS outside loopback, restrict request rates and disable query logging. |
| Stored instructions and MCP | Data-only projections, no artifact execution, read-only MCP by default | A model can still act on malicious text. Require human approval for consequential actions. A claim or a link is insufficient proof. Keep identities and outboxes separate. |
| Lost response | Original request, idempotent ACK, blocked queue, Notion uncertainty markers | Never clear an uncertain create on timeout alone. Preserve publisher metadata during recovery. Use a single publisher per destination. |
| Deletion and export | New projects are local. Explicit export includes previously queued rows. FIP writes and Notion are separate destinations | Review recipients and pending history first. A local policy change does not recall earlier copies. Remove remote copies, revoke grants and expire backups independently. |

Default retention removes delivered local legacy events older than 90 days. Pending rows, the FIP ledger, acknowledgments, quarantine, copies and external projections can outlive that window. Stop writers and back up first. `chronicle export --project PROJECT_ID` emits legacy JSONL, not a full backup. `chronicle purge --project PROJECT_ID` targets delivered local events and matching spool files. Including pending rows can destroy undelivered work. Notion cleanup is separate and can affect shared summaries. Corrections normally append revisions. There is no complete per-person FIP erasure workflow. Do not store regulated data unless you have an applicable deletion process. After a disclosure, isolate destinations and rotate exposed credentials even if the record is removed.

## По-русски

О чувствительной проблеме сообщи через закрытый канал GitHub, если он доступен, либо запроси приватный способ связи без описания деталей. Укажи версию и воспроизведение на вымышленных данных. Не прикладывай журнал, ключи или рабочие настройки.

- Разделяй пользователей на уровне ОС и каталоги хранения. Файлы SQLite и резервные копии не зашифрованы самим Chronicle. Защити диск. Не пересылай адрес просмотра и не открывай его порт наружу.
- Автоматический сбор ограничен. Имена файлов, пути, ветки и явные отчёты всё равно могут раскрыть сведения. Исключай чувствительные проекты заранее. Маскировка не даёт полной гарантии.
- Используй разные права для чтения и записи, отдельные очереди и HTTPS. После отзыва проверь новый запрос. Уже начатый запрос может завершиться. Относись к тексту и ссылкам как к недоверенным данным. Для значимых действий требуется проверка человеком.
- По умолчанию данные остаются локально. Разрешение отправки затрагивает ранее накопленные записи. MCP и Notion подключаются отдельно. Смена политики не отзывает отправленные копии.
- Через 90 дней удаляются только подтверждённые события местного журнала. Экспорт JSONL не заменяет копию. До очистки останови запись и сделай снимок. Команда purge затрагивает доставленные события проекта и соответствующие входящие файлы. Удаление ожидающих событий необратимо. Копии, карантин, удалённые проекции и история FIP требуют отдельной процедуры. Для исправлений добавляй ревизию. Полного удаления сведений об одном человеке из FIP пока нет. При утечке отзови ключи независимо от удаления записи.
