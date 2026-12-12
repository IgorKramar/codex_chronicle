# Codex CLI acceptance

[Русский](#проверка-codex-cli) · [Codex hooks](https://developers.openai.com/codex/hooks/) · [CLI reference](https://developers.openai.com/codex/cli/reference/) · [JSONL events](https://developers.openai.com/codex/noninteractive/)

The probe requires an authorized account, a reviewed build installed in an active virtual environment and a dedicated private Codex profile. Live turns can use quota. Run only with explicit approval. Keep the profile outside the source checkout. Never copy an existing login or trust database. Use a private disk-backed parent for both directories. The CLI may retain local session history for resume. Protect it like credentials.

For a **new** profile on Linux, choose private paths and ensure `codex`, `chronicle`, `git` and `python` are on PATH. The example runs setup in a subshell so the normal profile stays unchanged. If the isolated plugin is already installed, omit the two Chronicle commands.

```sh
P="$HOME/.cache/chronicle-acceptance"
D="$HOME/.cache/chronicle-run-01"
(
    set -eu
    umask 077
    mkdir -m 700 "$P" "$P/home" "$P/codex"
    export HOME="$P/home" CODEX_HOME="$P/codex" CHRONICLE_HOME="$P/config"
    cd "$P/home"
    chronicle init
    chronicle install
    codex login
    codex
)
```

In that CLI, inspect the installed plugin and review its hook commands in `/hooks`. Approve only the intended Chronicle hooks, then exit. Leave any required trust or login decision to the account owner. From the repository with your normal environment restored, run the following command only when you intend to start real sessions and signal the two disposable children.

```sh
python scripts/real_codex_e2e.py --profile "$P" --directory "$D" --run-live --faults
```

The script refuses to reuse a results directory. A missing login writes a blocked result. The ordinary run without `--faults` stops after two sessions with a partial result. Only the complete lifecycle exits successfully. Use a native POSIX CLI executable for signal tests. Wrappers can intercept signals. A CLI that exits without the requested hook produces partial evidence. The test never looks up a PID in a file.

- The first turn must register a session, submit a prompt, invoke a tool, produce a matching one-line check, successfully run that exact command, stop and end. The probe compares normalized hook records with the CLI thread identifier and completed command metadata. It never writes raw hook input, command output or transcripts to its report.
- A different session must successfully invoke `chronicle context` for the same project and cite the previous end event. The expected identifier stays outside the prompt.
- Fault mode starts two additional threads. After tool startup it requests an interrupt in one and kills only its own CLI child in the other. It requires the interrupt hook and rejects a fabricated clean ending on the crashed thread. Each resume targets the exact UUID and must show a resume hook, a completed check and a session end. At least one derived checkpoint is required. The probe drives the local worker itself, so this does not verify daemon autostart.
- Inspect `evidence.json` in the private result directory for missing hooks and per-turn outcomes. Desktop and WSL require separate host-specific runs. Unit tests cover the verifier only.

## Combined test with Notion

Use `scripts/live_e2e.py` with the same profile, a fresh directory and `--run-live` only in an entirely separate disposable Notion workspace. This optional two-project test does not run signal tests. Set `CHRONICLE_TEST_NOTION_TOKEN_FILE` to an absolute, private file provided by the test secret store and `CHRONICLE_TEST_NOTION_PAGE_ID` to a test root named exactly `CODEX CHRONICLE — Development Observatory`. It must have only one plain paragraph, `CHRONICLE-DISPOSABLE-ROOT`. The harness refuses existing collections and ordinary personal pages. It creates databases and leaves synthetic pages for independent verification. Never use the smaller publisher-only sandbox for this run. The independent Python check executes only an exact allowlisted line using isolated Python, hashing the verified bytes including line endings.

## Проверка Codex CLI

Запускай проверку только после разрешения на использование квоты. В отдельном профиле выполни штатный вход, проверь плагин и разреши его обработчики через `/hooks`. Затем выйди из этого профиля и запусти команду выше из корня репозитория. Для каждой попытки нужен новый каталог результатов.

Первая сессия создаёт и запускает проверочный файл. Следующая должна найти в памяти проекта идентификатор последнего события первой сессии и вернуть его. Параметр `--faults` разрешает прервать и аварийно завершить два собственных тестовых процесса CLI, затем возобновить оба сеанса по точным идентификаторам. Обычный запуск без этого параметра даёт частичный результат. Обработку очереди выполняет сам сценарий. Автозапуск службы, Desktop и WSL проверяются отдельно.

Не публикуй профиль и каталог результатов. В `evidence.json` видно, каких событий не хватает. Для проверки с Notion нужна отдельная временная рабочая область с пустой тестовой страницей и единственным маркером из предыдущего раздела. В личном пространстве эту проверку не запускай.
