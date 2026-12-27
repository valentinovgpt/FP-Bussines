# Architecture

## Current implementation

Репозиторий содержит два явно разделённых слоя:

- `index.html`, `styles.css`, `app.js` — браузерная демонстрационная витрина.
  Она не является источником истины для оплаты и не выдаёт товар.
- `app/` — канонический backend-worker релиза. `python -m app` подключается к
  FunPay, слушает новые заказы, атомарно резервирует товар в `DATA_DIR` и
  отправляет покупателю подарок. Telegram-бот используется для статуса и
  пополнения инвентаря.
- `Dockerfile` и корневой `docker-compose.yml` — воспроизводимый production
  entrypoint backend-worker.
- `funpay-cardinal/` — исходники upstream Cardinal. First-party плагин
  `plugins/funpay_commerce_os.py` в репозитории отсутствует и не входит в
  текущий runtime.

## Product flow

Для текущего production-пути: FunPay событие нового заказа → поиск лота в
`data/inventory.json` → атомарное резервирование → сообщение покупателю через
FunPay → уведомление Telegram-администраторов. При пустом лоте выдача не
происходит, а администратор получает уведомление.

Браузерная витрина сохраняется как демонстрационный UI. Её локальные заказы не
подтверждают оплату FunPay и не должны использоваться как платёжный backend.

## Production boundary

Автономность текущего релиза означает worker без ручного запуска каждого
заказа, но для работы нужны реальные `TELEGRAM_BOT_TOKEN`, `FUNPAY_GOLDEN_KEY`
и `TELEGRAM_ADMIN_IDS`. Без этих секретов контейнер намеренно завершается с
понятной ошибкой. Credentials и доступ к FunPay не подменяются моками в
production packaging.

## Change rule

Изменение архитектуры требует обновления этого документа, `docs/DECISIONS.md`, `docs/CHANGELOG.md` и связанной задачи.
