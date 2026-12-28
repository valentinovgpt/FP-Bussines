# FunPay Commerce OS

Совместный проект двух владельцев для управления цифровыми товарами, заказами и FunPay-интеграциями.

## Текущее состояние

Release candidate предоставляет server-owned HTTP API, SQLite ledger, статическую storefront и degraded startup без внешних секретов. Браузер не подтверждает оплату самостоятельно. `POST /api/v1/orders` остаётся отключённым до подключения проверенного payment/FunPay event provider.

Для production-аккаунта Cardinal является единственным FunPay/Telegram runtime:
`funpay-cardinal/plugins/funpay_commerce_os.py` подключается к штатной
автовыдаче Cardinal и записывает результат в SQLite ledger, если `app.storage`
доступен. Корневой worker нельзя запускать одновременно с Cardinal для того же
аккаунта. Подробные шаги и fallback-режим описаны в
`funpay-cardinal/INTEGRATION.md`.

**One runtime rule:** run exactly one FunPay runtime for an account: Cardinal or the root worker, never both.

## Быстрый запуск API/storefront

Требуется Python 3.12.

```bash
python -m app
```

Откройте [http://127.0.0.1:8080](http://127.0.0.1:8080). Проверка состояния доступна по [http://127.0.0.1:8080/health](http://127.0.0.1:8080/health). Этот standalone worker не запускается вместе с Cardinal.

Для контейнера:

```bash
docker build -t funpay-commerce-os .
docker run --rm -p 8080:8080 -v fco-data:/app/data funpay-commerce-os
```

## Проверки

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m unittest tests.test_cardinal_plugin -v
python scripts/check_single_runtime.py
node --check app.js
python -m compileall -q app ops tests funpay-cardinal
```

## Структура

- `app/` содержит worker, HTTP API, SQLite storage и FunPay service.
- `funpay-cardinal/` содержит исходники/инструкции интеграционного adapter.
- `funpay-cardinal/plugins/funpay_commerce_os.py` — Cardinal bridge без второго polling worker.
- `ops/` содержит readiness checks.
- `tests/` содержит regression tests.
- `docs/` содержит общий контекст, решения, задачи и roadmap.

Секреты хранятся в окружении и не добавляются в GitHub.
