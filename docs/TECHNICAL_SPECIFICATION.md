# Technical Specification

## MVP implemented

- Адаптивная витрина цифровых товаров.
- Категории каталога: валюта, предметы, аккаунты.
- Создание демо-заказа с идентификатором.
- Операционная панель с количеством заказов и выручкой.
- История последних заказов в браузере.
- Прототип автоматических действий после оплаты.

## Production requirements

- Backend API и база данных.
- Реальные статусы оплаты и webhooks.
- Защищённая выдача цифрового товара.
- Роли владельцев и аудит действий.
- Тесты, CI и защищённая `main`.

## Backend stack

- Python 3.12.
- FastAPI and Pydantic v2 for HTTP API and contracts.
- PostgreSQL 16 as the persistent business-data store.
- SQLAlchemy 2.x async and Alembic for data access and migrations.
- Redis 7 for cache, distributed locks, queues, and retry coordination.
- httpx for marketplace adapters and external APIs.
- pytest, pytest-asyncio, and Ruff for tests and code quality.

The target backend is a modular monolith with domains for stores, marketplaces, catalog, orders, inventory, finance, suppliers, fraud, analytics, auth, and audit. FunPay Cardinal remains an integration component behind marketplace boundaries.

## CI commands

The current CI validates Python syntax and the static storefront. After the backend scaffold is added, it will also run `ruff check`, `ruff format --check`, and `pytest`.
