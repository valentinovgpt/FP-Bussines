# Development Roadmap

## Phase 0 — Audit and bootstrap

Выполнено: аудит репозитория и единая документация.

## Phase 1 — Storefront MVP

Выполнено: адаптивный каталог, фильтры, заказ, операционная панель и demo automation.

## Phase 2 — Backend foundation

В работе: выбран SQLite для worker foundation, добавлены миграция схемы,
таблицы orders/inventory_items/delivery_attempts, идемпотентный order ID и
резервирование с rollback. Остались API, authentication и production migrations.

## Phase 3 — FunPay automation

Добавить безопасные интеграции, обработку событий, ручную reconciliation для
неопределённых доставок, полноценный retry policy, audit log и payment-state
verification.

## Phase 4 — CI and operations

Добавить lint, tests, build, deployment, monitoring, branch protection и release process.
