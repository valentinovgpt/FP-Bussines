# Release Runbook

This repository supports two mutually exclusive profiles. For the requested
production FunPay account, **FunPay Cardinal is the only event and Telegram
runtime**; install `funpay-cardinal/plugins/funpay_commerce_os.py` and follow
`funpay-cardinal/INTEGRATION.md`. The root worker/API profile is useful for a
standalone storefront or a separate account, but must not run alongside
Cardinal for the same account.

## Local verification

```bash
python -m pip install -r requirements-dev.txt
python -m compileall -q app ops tests funpay-cardinal
python -m ruff check ops tests
python -m unittest tests.test_cardinal_plugin -v
python scripts/check_single_runtime.py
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

## Cardinal production profile

Run exactly one Cardinal process for the FunPay account. Keep native
`FunPay.autoDelivery=1` and Telegram enabled. The bridge records Cardinal's
verified post-delivery result in `data/store.db` when `app.storage` is on the
Python path; otherwise it writes a private fallback audit file. It never starts
a second runner or bot. Run `python scripts/check_single_runtime.py` before
startup and treat exit code `2` as a release blocker.

Do not expose the SQLite database, fallback file, Cardinal `configs`,
`storage/products`, or `logs` through the HTTP server. They can contain
inventory, buyer data, Golden Key, Bot Token, or order state.

## Degraded startup

The root entry point imports `aiogram` and `FunPayAPI` lazily. If either package
is missing, worker configuration is incomplete, or FunPay startup fails because
of DNS/network availability, the process does not exit. It keeps SQLite-backed
API and static assets online and `/health` reports `status: degraded`,
`worker_offline: true`, and a non-secret `worker_reason`. `POST /api/v1/orders`
still returns `payment_not_configured`; degraded mode never treats a browser
request as payment. This root profile must not be started alongside Cardinal.

## Standalone API/storefront container baseline

Build and run the root worker only when Cardinal is not running for the same
FunPay account:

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

## Backup and restore

Create a ZIP backup from a stopped runtime or a maintenance window. The utility
uses SQLite's online backup API for a consistent `store.db` snapshot and copies
the remaining data files without including transient WAL/SHM files:

```bash
python scripts/backup_restore.py backup \
  --data-dir data --output backups/fco-$(date -u +%Y%m%dT%H%M%SZ).zip
```

Restore only into a separate, empty directory first and validate it before
swapping it into service:

```bash
python scripts/backup_restore.py restore \
  --archive backups/fco-20260101T120000Z.zip --target-dir recovery/data
```

The restore rejects non-empty targets unless `--force` is explicit and rejects
absolute or parent-traversal archive paths. Keep backup archives outside the
web root with restrictive permissions. A restore drill is still required before
production and must record the archive, target, validation result, and operator.

## Pre-release gate

Do not release until all of these are true:

1. The selected runtime is explicit: Cardinal-only for the production account,
   or root worker-only for a separate account.
2. The order ledger and inventory reservation/rollback are transactional and
   idempotent.
3. Real payment/order status is verified server-side; browser `localStorage`
   is not the source of truth.
4. A staging FunPay lot and Telegram admin account complete a test purchase,
   duplicate-event test, delivery-failure recovery test, and restart test.
5. CI is green on a clean checkout and the chosen host has persistent storage,
   secret injection, logs/alerts, backup/restore, and rollback instructions.
6. `main` is protected by reviewed PRs and required CI checks.

## Rollback

Keep the previous image or commit available. Stop new order intake, preserve
logs and the order ledger, restore the previous version, and manually review
any order whose delivery state is not terminal. Never rotate or paste a live
Golden Key or Bot Token into GitHub issues, commits, or chat.
