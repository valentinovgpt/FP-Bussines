# Project Context

FunPay Commerce OS — совместный коммерческий и технический проект двух равноправных владельцев.

## Текущее состояние

Репозиторий содержит рабочий release-candidate приложения.

- Python worker с SQLite order/inventory ledger.
- HTTP API для health, каталога и owner-only чтения заказов.
- Статическая storefront, подключаемая к server-owned API.
- Degraded startup без внешних секретов и optional worker packages.
- FunPay Cardinal adapter с idempotent обработкой событий.
- Dockerfile с непривилегированным пользователем и persistent volume.
- GitHub Actions с compile, lint, tests и Dockerfile/readiness checks.

Браузер не создаёт оплаченные заказы. `POST /api/v1/orders` возвращает `payment_not_configured`, пока не подключён проверенный payment/FunPay event provider.

## Запуск

Для локального запуска API и storefront без worker-секретов:

```bash
python -m app
```

Скопируйте `.env.example` в `.env` при необходимости. API по умолчанию доступен на `http://127.0.0.1:8080`.

Для Docker:

```bash
docker build -t funpay-commerce-os .
docker run --rm -p 8080:8080 -v fco-data:/app/data funpay-commerce-os
```

## Рабочие правила

- Один общий GitHub-репозиторий и единая история.
- `main` хранит стабильное состояние.
- Изменения проходят через ветки и Pull Requests.
- Секреты не хранятся в Git.
- Для одного FunPay-аккаунта запускается только один источник событий, чтобы исключить двойную выдачу.
