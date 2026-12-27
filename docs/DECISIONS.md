# Decisions

## ADR-0001 — GitHub как источник истины

Код, задачи, документация и история хранятся в общем репозитории `valentinovgpt/FP-Bussines`.

## ADR-0002 — Стабильная main

Новые изменения проходят через ветки и Pull Requests.

## ADR-0003 — Документация как память проекта

Контекст, координация, решения и roadmap хранятся в `docs/`.

## ADR-0004 — Секреты вне репозитория

Секреты хранятся в GitHub Secrets или отдельном защищённом хранилище.

## ADR-0005 — Python modular monolith для backend

Для backend выбран Python 3.12 с FastAPI, Pydantic v2, PostgreSQL 16, SQLAlchemy 2.x и Alembic. Redis 7 применяется для кэша, блокировок и фоновых задач. FunPay Cardinal подключается через marketplace adapter boundary.

## ADR-0006 — CI проверяет существующие компоненты

CI запускается на push в `main` и на Pull Request. Он проверяет текущий Python-код и статический storefront без установки runtime-зависимостей интеграции. Зависимости и backend-тесты подключаются вместе с backend scaffold.
