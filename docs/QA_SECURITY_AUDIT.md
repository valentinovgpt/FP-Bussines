# QA and security audit

Date: 2026-12-27
Target: 'release/funpay-autonomous' / PR #5

## Checks

- Source review covers environment handling, Telegram polling, FunPay event
  retries, inventory and order ledger persistence, Docker hardening, and the
  public HTTP surface.
- The release branch contains no populated '.env' file or credential value;
  required secrets are read from environment variables only.
- The HTTP order endpoint rejects browser-created orders with HTTP 409, so the
  storefront cannot mark an unpaid click as paid.

## Fix included

'app/instance_lock.py' adds a cross-platform advisory lock. The worker now
refuses to start when another process already owns the same data directory.
This prevents Telegram polling conflicts (409) and accidental two-worker
consumption of the same inventory.

## Operator blockers

1. A real FunPay/Telegram staging order is still required. Automated tests
   cannot validate external delivery or account permissions.
2. The ledger's processing lease is intentionally finite. A crash after an
   external FunPay message is sent but before the 'delivered' write can still
   cause a duplicate on a later retry; monitor logs and use a test lot before
   production. Exactly-once delivery requires an idempotency key supported by
   the external messaging API.
3. Do not run a second copy with the same Telegram bot token or FunPay account.
   The new lock catches same-data-directory launches; separate directories are
   still an operator error.
4. Rotate any credentials that were ever pasted into chat or logs before the
   production launch.

## Release gate

Keep the PR open until CI passes, Docker build/compose config succeeds, and the
operator checklist in 'docs/RELEASE_CHECKLIST.md' is completed on the target
host.