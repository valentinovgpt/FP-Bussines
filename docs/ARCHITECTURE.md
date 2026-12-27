# Architecture

## Current implementation

FunPay Commerce OS сейчас содержит клиентский MVP без backend-интеграций.

- `index.html` — витрина и операционная панель.
- `styles.css` — адаптивная визуальная система.
- `app.js` — каталог, фильтры, создание заказов, метрики и локальное состояние.
- `localStorage` — не используется для цен, статусов или истории заказов; браузер хранит только UI-состояние при необходимости.
- `app/http_api.py` — минимальный HTTP API: health, server-owned catalog, owner-only order reads.
- `app/storage.py` — SQLite persistence для заказов, inventory items и delivery attempts.
- `funpay-cardinal/plugins/funpay_commerce_os.py` — verified Cardinal adapter; он записывает результат штатной FunPay-выдачи в тот же SQLite ledger и не отправляет второй товар.
- `data/store.db` — runtime database for the Telegram/FunPay worker; legacy `data/inventory.json` is imported once when the database is empty.

## Product flow

Витрина читает каталог и состояния с backend. Пока подтверждённая оплата не подключена, оформление отключено: браузер не создаёт оплаченные заказы и не запускает выдачу.

## Backend foundation

The worker now stores order and inventory state in SQLite. A FunPay order ID is
the idempotency key. Inventory is reserved atomically, delivery attempts are
recorded, and failed sends release the reservation. A successful external send
is followed by a delivery commit. If the process dies between the external send
and the commit, the reserved order must be reconciled manually rather than
silently consuming a second item.

The SQLite layer is a foundation, not a payment guarantee. The browser demo
still does not establish payment and must not be treated as a production
checkout until it is connected to an authenticated backend.

FunPay Cardinal is the source of truth for the external `NEW_ORDER` event and
the actual buyer delivery. The adapter accepts only Cardinal's verified event
handler path, records the outcome idempotently, and never treats browser/API
requests as payment confirmation.
Only one FunPay event source may run for an account at a time: do not run the
standalone `app` worker alongside Cardinal for the same account.

The process has a degraded startup path: optional worker imports and network
startup failures leave the SQLite HTTP API and allow-listed static storefront
available. `/health` exposes the worker offline state and a reason without
logging or returning secret values.

## Next architecture step

Для production-автоматизации требуется backend с авторизацией владельцев, каталогом, заказами, платежными событиями, выдачей цифровых товаров, audit log и защищёнными интеграциями. Технологический стек backend пока не выбран.

## Change rule

Изменение архитектуры требует обновления этого документа, `docs/DECISIONS.md`, `docs/CHANGELOG.md` и связанной задачи.
