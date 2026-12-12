# Contributing · Участие в разработке

Start with a small issue and synthetic reproduction. Branch from main. Use Python 3.11 or 3.12 in a clean environment. Keep runtime code independent of optional adapters. Include a regression test and update both language guides. Review the [privacy policy](SECURITY.md) before sharing results.

```sh
python -m pip install -r requirements-dev.lock
python -m pip install --no-deps -e .
ruff check src tests scripts packages deploy
ruff format --check src tests scripts packages deploy
python scripts/check_fip_compatibility.py
python -m mypy src/chronicle packages/fip-contracts/src
pytest -q -rs
python -m build
python scripts/check_distribution.py
python -m build packages/fip-contracts
```

Regenerate and compare both OpenAPI files after API changes. Preserve the frozen FIP baseline. Use a disposable PostgreSQL cluster only. Live integrations are opt-in. Include limitations and separate mock results from live checks in your pull request.

Начни с задачи и небольшого примера на вымышленных данных. Создай ветку от main. Выполни команды выше в чистом окружении Python 3.11 или 3.12. Добавь регрессионный тест и обнови оба руководства. Сохрани совместимость FIP и проверь оба описания OpenAPI. Используй отдельный тестовый PostgreSQL. Отделяй имитацию от живой проверки. Перед отправкой проверь, что в материалах нет приватных данных.
