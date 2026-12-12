# Подключение существующего Notion Observatory

Корень уже существует: [CODEX CHRONICLE — Development Observatory](https://app.notion.com/p/3fe99aa2eb7b815ba30ed0a315146484), ID `3fe99aa2-eb7b-815b-a30e-d0a315146484`. Чтение через ChatGPT проверено 2026-10-19; это **не** проверка доступа отдельной интеграции Publisher. На странице находятся заголовки и пояснения, а не базы данных.

## Отдельная интеграция

1. Откройте https://www.notion.so/profile/integrations и создайте внутреннюю интеграцию Chronicler для нужного workspace. Достаточны Read content, Insert content, Update content; доступ к пользователям и комментариям не требуется.
2. В меню существующей страницы выберите Connections / Add connections, подключите интеграцию. Если она не видна, проверьте workspace, права владельца страницы и политику администратора workspace. Дочерние базы должны наследовать доступ.
3. Выполните команды в **своём локальном терминале**, не в переписке:

```bash
chronicle init
chronicle notion --root 3fe99aa2-eb7b-815b-a30e-d0a315146484
chronicle notion --set-token
chronicle notion --check
```

`--set-token` использует скрытый ввод getpass; создаёт новый файл `~/.chronicle/secrets/notion_token` с mode 600. Значение не выводится и не входит в config.json. На Windows дополнительно ограничьте ACL файла своей учётной записью через Properties → Security. При повторной настройке команда откажется перезаписывать файл: сначала сохраните новый токен в новом закрытом файле, задайте `NOTION_TOKEN_FILE`, проверьте доступ, отзовите прежний токен в Notion и удалите старый файл.

Для сервера / контейнера используйте секретный файл вне checkout и переменные:

```bash
export NOTION_PARENT_PAGE_ID=3fe99aa2-eb7b-815b-a30e-d0a315146484
export NOTION_TOKEN_FILE=/private/chronicle/notion_token
export CHRONICLE_NOTION_PROJECTS=AUTHORIZED_PROJECT_ID
```

`NOTION_PARENT_PAGE_ID` означает **готовый корень**. Старый `NOTION_PARENT` сохраняет прежнюю семантику контейнера, внутри которого Publisher ищет/создаёт корень. Не используйте старый параметр для этой страницы. `NOTION_TOKEN` также поддерживается для secret managers. Файл токена с групповым/общим доступом на Unix отвергается.

## Проверка записи

Сначала выполните read-only `--check`. HTTP 401 — токен не принят; 403 — недостаточные capabilities; 404 — проверьте ID, workspace и подключение интеграции к странице (Notion может скрывать отсутствие прав за 404). Успешное чтение не доказывает право записи.

Для отдельной проверки Publisher подготовь пустую закрытую страницу с абзацем `CC-NOTION-PROBE-20261212`. Дай отдельной тестовой интеграции доступ только к ней. Укажи идентификатор этой страницы в `CHRONICLE_TEST_NOTION_PAGE_ID`, абсолютный путь к защищённому файлу тестового токена в `CHRONICLE_TEST_NOTION_TOKEN_FILE` и новый абсолютный каталог для квитанции в `CHRONICLE_TEST_RECEIPTS`. Обычные настройки публикации не используются.

```bash
CHRONICLE_LIVE_NOTION=1 python -m pytest -q tests/test_live_notion.py
```

Сценарий записывает уникальное название в защищённую квитанцию, создаёт одну синтетическую страницу и намеренно отбрасывает подтверждение сервиса. После перезапуска Publisher ищет страницу по названию, сверяет повторную операцию, обновляет и перечитывает данные. В корзину отправляется только созданный объект. Подтверждение очистки требует повторного чтения. Если выполнение прервалось, сначала сверь `probe.json` со страницей. Не повторяй создание вслепую. Проверки отказа доступа, 429, 529 и задержки Retry-After выполняются отдельно на искусственных ответах. Не вызывай перегрузку сервиса ради теста.

## Isolated acceptance

Use a dedicated integration with access only to a blank private page containing the paragraph `CC-NOTION-PROBE-20261212`. Set CHRONICLE_TEST_NOTION_PAGE_ID, CHRONICLE_TEST_NOTION_TOKEN_FILE (absolute private file) and CHRONICLE_TEST_RECEIPTS (new private directory). The command above uses the real publisher transport, injects a lost acknowledgment after creation, reconciles by unique title and verifies update and trash. Reconcile any incomplete probe.json manually before retrying. The [combined test](codex-acceptance.md) requires a different disposable workspace. No live publisher result follows from a successful connector edit.
