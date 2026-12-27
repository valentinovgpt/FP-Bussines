# Release audit: FunPay Commerce OS

Дата аудита: 2026-12-27  
Ветка аудита: `agent/audit`  
Репозиторий: `valentinovgpt/FP-Bussines`

## Итог

Репозиторий **не готов к релизу автономного FunPay-магазина**. В нём одновременно присутствуют:

- демонстрационная браузерная витрина (`index.html`, `app.js`, `localStorage`), не подключённая к backend и FunPay;
- отдельный Python-воркер FunPay + Telegram (`app/`), который не имеет production-хранилища, идемпотентности и надёжной обработки ошибок;
- документация интеграции с FunPay Cardinal, но самого заявленного плагина `plugins/funpay_commerce_os.py` в репозитории нет.

Минимальная безопасная цель ближайшего релиза: выбрать **один** runtime-путь (рекомендуется Cardinal plugin или Python worker, но не два конкурирующих пути), добавить проверки/идемпотентность/персистентность, закрыть секреты, CI и воспроизводимый deployment, затем провести тестовый заказ на отдельном аккаунте или тестовом лоте.

## Блокеры релиза (P0)

### P0-1. Браузерная витрина создаёт фиктивно оплаченные заказы

**Доказательство:** `app.js:1` создаёт заказ прямо в `buy()` и записывает `status:'Оплачен'`; все данные хранятся в `localStorage`.

Покупатель может увидеть успешную оплату и автовыдачу без фактического платежа, FunPay-события или выдачи товара. Это допустимо только как явно маркированный demo-прототип. Для production витрина должна вызывать backend, а backend должен принимать только подтверждённое событие оплаты/заказа.

### P0-2. Заявленный Cardinal plugin отсутствует

**Доказательство:** `funpay-cardinal/INTEGRATION.md:3,17` утверждает, что добавлен `plugins/funpay_commerce_os.py`, но такой файл не входит в Git (`git ls-files` и дерево `funpay-cardinal/` его не содержат). `funpay-cardinal/.gitignore` также исключает `/plugins`, а `funpay-cardinal/.dockerignore:15` исключает `plugins` из build context.

Следствие: инструкция установки не приводит к рабочей интеграции. Необходимо добавить проверенный плагин в отдельный tracked path или явно документировать скачивание из доверенного релизного артефакта, убрать противоречие с `.gitignore/.dockerignore` и проверить загрузку Cardinal.

### P0-3. Успешная выдача падает при уведомлении администраторов

**Доказательство:** `app/__main__.py:37` итерирует `bot._admin_ids`, но `aiogram.Bot` не предоставляет такой публичный атрибут. На `app/__main__.py:60` в функцию уже передаётся `settings.telegram_admin_ids`; нужно использовать этот аргумент.

Заказ может быть отправлен покупателю, после чего обработчик завершится исключением. Это ломает наблюдаемость и может вызвать повторную обработку события.

### P0-4. Нет идемпотентности и защиты от повторной выдачи

**Доказательство:** `app/funpay_service.py:27-29` передаёт каждое `NEW_ORDER` в обработчик; `app/__main__.py:22-36` сразу резервирует товар и выдаёт его. Нет журнала обработанных order ID, транзакции, блокировки или атомарного статуса `received -> reserved -> delivered`.

При повторной доставке события, перезапуске или сбое после отправки товар может быть выдан дважды либо без возможности расследования. Для денег и цифрового товара это релизный блокер.

## Критические риски (P1)

### P1-1. Товар теряется при ошибке FunPay/связи

`app/__main__.py:35-36` удаляет товар из inventory до `send_to_buyer()`. Если `get_chat_by_name()` или `send_message()` падает, товар не возвращается. Нужны состояния резерва, retry с backoff, возврат резерва при окончательной ошибке и audit log.

### P1-2. Inventory не рассчитан на несколько процессов/потоков

`app/inventory.py:23-38` читает JSON, меняет список и пишет файл без межпроцессной блокировки. Два обработчика могут зарезервировать одну позицию или перезаписать изменения. `.tmp/.bak` не являются транзакцией и не имеют fsync/lock. Для автономного магазина нужен SQLite/PostgreSQL либо файловый lock с журналом, лучше SQLite с уникальным order ID.

### P1-3. FunPay listener бесконечен, без управляемой остановки и дедупликации

`app/funpay_service.py:24-39` создаёт фоновый поток и бесконечный цикл, ловит любой `Exception`, пишет лог и ждёт фиксированные `poll_seconds`. Нет cancellation, backoff с верхним пределом, health state, graceful shutdown, обработки переполнения очереди и сохранения offset/last event.

### P1-4. Нет тестов, CI, lint/type-check или release build

В репозитории нет каталога tests, `pyproject.toml`, `pytest`, GitHub Actions или frontend build/test. `python -m compileall` проходит по Python-коду только синтаксически и выдаёт SyntaxWarning в `funpay-cardinal/first_setup.py` и `funpay-cardinal/main.py`. Это не доказывает рабочую интеграцию.

### P1-5. Секреты и конфигурация не имеют production-проверок

`app/config.py:20-37` может завершиться необъяснимым `ValueError` при повреждённых `TELEGRAM_ADMIN_IDS` или `FUNPAY_POLL_SECONDS`; отсутствует проверка положительного poll interval, формата ID и безопасных значений. `.env.example` показывает Golden Key, но нет startup checklist, ротации, least privilege и запрета запуска с тестовыми/production данными одновременно.

### P1-6. Два конкурирующих пути выдачи не определены

`app/` реализует собственную выдачу, а `funpay-cardinal/INTEGRATION.md` описывает Cardinal как другой путь, причём интеграционный файл отсутствует. Не определены источник истины для inventory, порядок обработки, кто отправляет сообщение покупателю, формат аудита и поведение при одновременном запуске. Нельзя запускать оба пути на одном FunPay-аккаунте.

## Важные дефекты и недостающие функции (P2)

- `app.js:1` использует `innerHTML` с данными товара/заказа без экранирования. Сейчас данные статичны, но при загрузке каталога с backend это станет XSS.
- Заказы в UI обрезаются до восьми элементов и не имеют даты/часового пояса, уникальность ID основана на последних шести цифрах timestamp (`app.js:1`).
- UI не имеет реальных состояний оплаты, доставки, ошибки, возврата, повторной попытки и поддержки покупателя.
- `app/telegram_bot.py:19-43` не имеет команд для order status, повторной выдачи, возврата резерва, audit log, health check и безопасного управления каталогом. Неадминистраторы получают молчаливый отказ, что затрудняет диагностику.
- `app/__main__.py:62-65` использует `asyncio.gather` без явной обработки исключения одного компонента и закрытия FunPay worker/Bot при остановке.
- `funpay-cardinal/docker-compose.yml` не задаёт healthcheck, image tag, read-only rootfs, resource limits, user, secrets или backup volume. `container_name` мешает нескольким экземплярам.
- `.github/` содержит только шаблоны Issue/PR. Нет CI, dependency pinning/lock-файла, SBOM, secret scan, release tag/checklist, rollback-процедуры.
- Документация сама называет backend, API, БД и CI не определёнными (`docs/ARCHITECTURE.md`, `docs/API_CONTRACTS.md`, `docs/DATABASE_SCHEMA.md`, `docs/DEVELOPMENT_ROADMAP.md`), хотя в корне уже появился worker. Документы нужно синхронизировать с выбранной архитектурой.
- `funpay-cardinal/main.py` содержит функции-заглушки `pass` (строки 11, 17, 23), а `funpay-cardinal/.gitignore` скрывает runtime plugins, что снижает воспроизводимость.

## Проверки аудита

Выполнено:

- просмотр README, архитектуры, roadmap, security, integration docs и всех корневых runtime-файлов;
- проверка tracked-файлов и отсутствия `funpay-cardinal/plugins/funpay_commerce_os.py`;
- `python -m compileall -q app funpay-cardinal` — синтаксическая компиляция завершилась, но появились `SyntaxWarning` в старом Cardinal-коде;
- статический grep по TODO/FIXME/pass/админским атрибутам и plugin paths;
- проверка состояния Git: рабочее дерево чистое на исходном коммите.

Не выполнено и не может считаться доказанным без credentials/тестового аккаунта:

- реальный вход в FunPay и обработка тестового заказа;
- отправка сообщения покупателю и поведение при сетевом сбое;
- запуск Telegram polling с реальным bot token;
- запуск Cardinal в Docker и загрузка плагина;
- end-to-end тест frontend/backend.

## Рекомендуемый план до релиза

1. **Зафиксировать архитектуру.** Выбрать Cardinal plugin или `app/` как единственный production runtime. Для текущего репозитория проще оставить Cardinal как транспорт FunPay и вынести общий inventory/order/audit слой в небольшой Python-пакет.
2. **Закрыть денежный контур.** Добавить persistent order ledger (SQLite минимум), idempotency по FunPay order ID, явные состояния, lock/transaction, retry/backoff, возврат резерва и audit log.
3. **Добавить реальный plugin/entrypoint.** Tracked-файл, plugin contract test, проверка `autoDelivery`, безопасная конфигурация, healthcheck и smoke test на fixture event.
4. **Разделить demo UI и production API.** Убрать утверждение «Оплачен» из чистого браузера; подключить backend или явно пометить demo. Экранировать динамические значения.
5. **Сделать воспроизводимый запуск.** `pyproject.toml`/lock, Dockerfile, compose example, `.env.example` с валидаторами, backup/restore, logs/metrics, graceful shutdown и runbook.
6. **Включить CI до merge.** compile, unit/integration tests с FunPay fixtures, ruff, mypy (по мере готовности), secret scan, dependency audit и smoke build.
7. **Релиз только после чек-листа.** Тестовый FunPay-лот, один тестовый заказ, повторное событие, отказ отправки, пустой stock, рестарт процесса и проверка Telegram-инцидента; затем tag, release notes, rollback и инструкция владельцу.

## Предлагаемые критерии готовности

- Повторная доставка одного `order_id` не выдаёт товар второй раз.
- После ошибки отправки товар остаётся доступен или находится в восстановимом резерве.
- Перезапуск не теряет статус заказа и audit trail.
- Один и только один production entrypoint обслуживает FunPay-аккаунт.
- CI зелёный на чистом checkout и Docker smoke test проходит без ручного редактирования кода.
- В релизном архиве нет Golden Key, Telegram token, cookies, runtime storage и неотслеживаемых plugins.
- Документация и UI не утверждают, что платёж/выдача произошли без подтверждённого backend event.
