# FunPay Commerce OS

Совместный проект двух владельцев для управления цифровыми товарами, заказами и FunPay-интеграциями.

## Текущее состояние

Release candidate предоставляет server-owned HTTP API, SQLite ledger, статическую storefront и degraded startup без внешних секретов. Браузер не подтверждает оплату самостоятельно. `POST /api/v1/orders` остаётся отключённым до подключения проверенного payment/FunPay event provider.

## Быстрый запуск

Требуется Python 3.12.

```bash
python -m app
```

Откройте [http://127.0.0.1:8080](http://127.0.0.1:8080). Проверка состояния доступна по [http://127.0.0.1:8080/health](http://127.0.0.1:8080/health).

Для контейнера:

```bash
docker build -t funpay-commerce-os .
docker run --rm -p 8080:8080 -v fco-data:/app/data funpay-commerce-os
```

## Проверки

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
node --check app.js
python -m compileall -q app ops tests funpay-cardinal
```

## Структура

- `app/` содержит worker, HTTP API, SQLite storage и FunPay service.
- `funpay-cardinal/` содержит интеграционный adapter.
- `ops/` содержит readiness checks.
- `tests/` содержит regression tests.
- `docs/` содержит общий контекст, решения, задачи и roadmap.

Секреты хранятся в окружении и не добавляются в GitHub.
