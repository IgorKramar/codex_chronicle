# 0.3.0a2 · Engineering preview

[Changes and acceptance](phase2.md) · [Upgrade and rollback](guide.md) · [Обновление и откат](guide.ru.md)

Stage only. No publication or tag. Python version 0.3.0a2, plugin version 0.3.0-alpha.2 and FIP contracts 1.0.0. Confirm the [distribution terms](rights.md), live acceptance, matching 12-hour evidence and owner authorization before release. The earlier preview notes below are historical.

Изменения для автора и открытые вопросы приведены в [реестре проверок](https://github.com/IgorKramar/codex_chronicle/issues/6). Сборки подготовлены для проверки. Предыдущие объявления ниже относятся к прежней версии.

## 0.3.0a1 · Local preview

[Verification and limitations](preview.md) · [Upgrade and rollback](guide.md) · [Порядок обновления](guide.ru.md)

**For Igor Kramar.** Chronicle now offers a local Observatory, scoped context packets with sources, an offline backup and restore path, and stronger checks on replay, project boundaries and MCP discovery. The Python version is 0.3.0a1. The plugin uses SemVer 0.3.0-alpha.1. FIP remains wire v1 and the standalone contract package remains 1.0.0. No automatic database rewrite is required. Review colon-bearing session identifiers before enabling Notion again. This preview has no stable release or package publication.

Build from a clean checkout of the reviewed commit on the feature branch. The base is main. Never use master to infer current acceptance. Use the [contributor commands](../CONTRIBUTING.md) and a private staging directory. In CI, confirm both Python versions on Linux and Windows plus PostgreSQL and dependency audit. Inspect the wheel and source archive and test an upgrade before any tag. Compare SHA-256 digests on a repeat build with the same SOURCE_DATE_EPOCH, interpreter and backend. Keep the two package trees separate. Never publish credentials or operational evidence. Release approval, distribution rights, real-provider acceptance and the long-duration report remain open.

## Для автора

В предварительную версию вошли локальный просмотр, сводка с источниками, резервная копия и проверка доставки. Версия пакета Python — 0.3.0a1, плагина — 0.3.0-alpha.1. Публичный контракт FIP не менялся. Автоматически переписывать базу не нужно. Перед включением Notion проверь старые ключи с двоеточиями. Для выпуска нужны решение о лицензии, завершённая приёмка и отдельное согласование. Сборка не опубликована в реестре пакетов.

## Drafts for the maintainer · Не опубликовано

**GitHub Release** — Codex Chronicle 0.3.0a1 adds a local activity viewer, bounded handovers and offline recovery. Try `chronicle observe --demo` and trace the conflicting decisions in Atlas. Read the acceptance report before enabling export.

**LinkedIn** — What should a new coding agent know before resuming a project? This Chronicle preview lets you inspect the source of a decision, see what is still disputed and cap the handover in bytes. Feedback on real handovers and gaps in the evidence would be welcome.

**Hacker News** — Show HN: Codex Chronicle, a local SQLite journal and handover tool for coding agents. The demo runs without an LLM account. The repository includes retrieval counterexamples, retry tests and the limits of the current deployment model.

**MCP community** — Looking for interoperability reports on a read-only-by-default stdio memory server. Please include the host, SDK version and whether project-scoped tool discovery and replay work in a synthetic setup. Leave out tokens and transcripts.

## Repeatable staging

Set SOURCE_DATE_EPOCH to the commit timestamp before building. Use identical Linux environments and a fresh checkout for each build. The local verification used Python 3.12.16, build 1.6.1, setuptools 84.2.1, wheel 0.48.0 and `python -m build --no-isolation` for both packages. The backend preserves timestamps in raw source archives. Stage into a new directory outside the checkout to normalize those headers, then compare the four digests across builds.

```sh
export SOURCE_DATE_EPOCH="$(git log -1 --format=%ct)"
python -m build --no-isolation
python -m build --no-isolation packages/fip-contracts
python scripts/check_distribution.py
python scripts/stage_release.py ../preview --epoch "$SOURCE_DATE_EPOCH"
(cd ../preview && sha256sum --check SHA256SUMS)
```

Контрольные суммы нужно сравнивать после подготовки каталога preview. Исходные архивы сборщика содержат время сборки. Скрипт приводит служебные поля к единому виду и оставляет оригиналы на месте. Подпись и публикация выполняются отдельно.

Use `python scripts/fip_package_probe.py` after building both packages. It reads versions from the two project files, tests independent installation and prints the result. It needs access to the contract package dependencies. The legacy publish_git_api.py helper only supports the historical master branch. Do not run that helper for this release. Submit a feature branch for review against main.

Для проверки самостоятельной установки контрактов после обеих сборок запусти `python scripts/fip_package_probe.py`. Понадобятся зависимости пакета контрактов. Старый скрипт publish_git_api.py предназначен для исторической ветки master. Для этой версии отправляй изменения отдельной веткой на проверку в main.
