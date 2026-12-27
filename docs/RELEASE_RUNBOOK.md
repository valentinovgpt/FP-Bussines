# Release Runbook

This is the release-operations baseline for the root worker. It does not claim
that the storefront is already a production payment UI or that live FunPay and
Telegram credentials are available.

## Local verification

```bash
python -m pip install -r requirements-dev.txt
python -m compileall -q app ops tests funpay-cardinal
python -m ruff check ops tests
python -m pytest -q
```

Required environment values are documented in `.env.example`:

- `TELEGRAM_BOT_TOKEN`
- `FUNPAY_GOLDEN_KEY`
- `TELEGRAM_ADMIN_IDS`
- `DATA_DIR`
- `LOG_LEVEL`
- `FUNPAY_POLL_SECONDS`
- `API_HOST`, `API_PORT`
- `ADMIN_API_TOKEN` (required for owner order endpoints; never copy it into the frontend)

Run the local readiness check with:

```bash
python -m ops.readiness
```

It verifies configuration and that `DATA_DIR` exists and is writable. It does
not call external services, so a `READY` result must not be interpreted as
successful FunPay or Telegram authentication.

## Degraded startup

The entry point imports `aiogram` and `FunPayAPI` lazily. If either package is
missing, worker configuration is incomplete, or FunPay startup fails because of
DNS/network availability, the process does not exit. It keeps SQLite-backed API
and static assets online and `/health` reports `status: degraded`,
`worker_offline: true`, and a non-secret `worker_reason`. `POST /api/v1/orders`
still returns `payment_not_configured`; degraded mode never treats a browser
request as payment.

## Container baseline

Build and run the root worker:

```bash
docker build -t funpay-commerce-os:dev .
docker run --rm --env-file .env \
  -v "$(pwd)/data:/app/data" \
  funpay-commerce-os:dev
```

The image runs as an unprivileged `appuser`, persists `/app/data`, copies the tracked
storefront assets, and serves them from the same HTTP API as `/`, `/index.html`,
`/app.js`, and `/styles.css`. It exposes a Docker healthcheck based on
`ops.readiness`. No secrets are copied into the
image. The image still requires a staging smoke test with safe credentials
before a real sale.

## Pre-release gate

Do not release until all of these are true:

1. The order ledger and inventory reservation/rollback are transactional and
   idempotent.
2. Real payment/order status is verified server-side; browser `localStorage`
   is not the source of truth.
3. A staging FunPay lot and Telegram admin account complete a test purchase,
   duplicate-event test, delivery-failure recovery test, and restart test.
4. CI is green on a clean checkout and the chosen host has persistent storage,
   secret injection, logs/alerts, backup/restore, and rollback instructions.
5. `main` is protected by reviewed PRs and required CI checks.

## Rollback

Keep the previous image or commit available. Stop new order intake, preserve
logs and the order ledger, restore the previous version, and manually review
any order whose delivery state is not terminal. Never rotate or paste a live
Golden Key or Bot Token into GitHub issues, commits, or chat.
