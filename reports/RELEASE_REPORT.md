# FunPay Commerce OS — release preparation report

Date: 2026-12-27 UTC
Repository: `valentinovgpt/FP-Bussines`
Release candidate commit: `b990c4c7e015763cee2d7a82d197d6b43e7de9d7`

## Work completed

Five independent GPT-6.2 Astra Ultra agents worked in isolated worktrees and their verified commits were integrated into `main`:

- `8bceebb` — full release audit and blocker report.
- `d5e79f5` — Python release smoke tests and QA checklist.
- `2cb3db7` + `d57f0e0` — production Docker/Compose, CI, healthcheck, release checks, and storefront asset packaging.
- `b519075` — API-backed storefront checkout states, safe DOM rendering, accessibility and responsive UI.
- `f9c0db6` + `b4f07aa` + `96f876a` — idempotent FunPay delivery, durable order ledger, atomic inventory recovery, safe HTTP API, and allow-listed static asset serving.

## Release-critical fixes

- Duplicate FunPay order events no longer deliver stock twice.
- Inventory is reserved atomically and returned when buyer delivery fails.
- Order state is persisted in `DATA_DIR/orders.json` with a retry lease.
- The invalid `bot._admin_ids` access was removed.
- Configuration validates admin IDs, positive intervals, and required runtime settings.
- The browser no longer pretends that a click is a paid order.
- `/api/orders` rejects browser-created orders with HTTP 409. Only a verified FunPay event can trigger delivery.
- `/api/products` exposes only sanitized `PRODUCT_CATALOG_JSON` data.
- `/health` is available.
- Static serving is allow-listed for `/`, `/index.html`, `/app.js`, and `/styles.css`; data and environment files are not exposed.
- Docker runs as a non-root user with a read-only root filesystem, a persistent data volume, healthcheck, and CI configuration.

## Validation

All checks passed locally:

- `python scripts/release_check.py`
- `python -m unittest discover -s tests -v` — **19 tests passed**
- `node --test tests/storefront-smoke.mjs` — **3 tests passed**
- `node --check app.js`
- `python -m compileall -q app scripts`
- `git diff --check`

Full command output is saved in `reports/release-validation-2026-12-27.log`.

## Known limits before real production use

- Docker is not installed in this environment, so `docker compose config` and the image build were not executed here.
- A real FunPay test order and Telegram polling require the owner's production/staging credentials and must be run on the target machine with non-production inventory first.
- `PRODUCT_CATALOG_JSON` must be populated with the real catalog; when unset, `/api/products` returns an empty list rather than inventing products.
- The old `funpay-cardinal/` tree remains legacy code. The canonical runtime is the root `app/` worker; do not run both runtimes against the same FunPay account.
- Legacy Cardinal files still emit Python `SyntaxWarning`s during compileall; they do not fail the current checks but should be cleaned in a separate maintenance change.

## Deployment handoff

1. Copy `.env.example` to `.env` on the target host.
2. Fill `TELEGRAM_BOT_TOKEN`, `FUNPAY_GOLDEN_KEY`, `TELEGRAM_ADMIN_IDS`, and the real `PRODUCT_CATALOG_JSON`.
3. Run `docker compose build --pull && docker compose up -d`.
4. Confirm the container is healthy and open the storefront on the configured `WEB_PORT`.
5. Run one controlled FunPay test order, then repeat the event/restart/failure scenarios in `docs/RELEASE_CHECKLIST.md` before enabling real inventory.

No credentials, cookies, runtime inventory, or order ledger were committed.
