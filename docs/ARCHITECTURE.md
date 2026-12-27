# Architecture

## Current implementation

FunPay Commerce OS сейчас содержит клиентский MVP без backend-интеграций.

- `index.html` — витрина и операционная панель.
- `styles.css` — адаптивная визуальная система.
- `app.js` — каталог, фильтры, создание заказов, метрики и локальное состояние.
- `localStorage` — временное хранилище демо-заказов.

## Product flow

Покупатель выбирает товар, создаёт заказ кнопкой покупки и видит его в панели операций. Интерфейс показывает статус оплаты и запуск автоматической выдачи как демонстрацию будущего orchestration layer.

## Next architecture step

Для production-автоматизации требуется backend с авторизацией владельцев, каталогом, заказами, платежными событиями, выдачей цифровых товаров, audit log и защищёнными интеграциями. Технологический стек backend пока не выбран.

## Change rule

Изменение архитектуры требует обновления этого документа, `docs/DECISIONS.md`, `docs/CHANGELOG.md` и связанной задачи.

## Target backend architecture

The production backend is a modular monolith on Python 3.12 and FastAPI. PostgreSQL is the source of persistent business data. SQLAlchemy 2.x and Alembic provide models and migrations. Redis provides cache, locks, queues, and retry coordination. External marketplaces use independent adapters so domain code does not depend on a specific marketplace API. FunPay Cardinal is integrated through the marketplace boundary.
