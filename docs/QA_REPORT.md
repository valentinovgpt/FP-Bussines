# QA report

This report is the dependency-light release gate for the current checkout. It
does not claim that a real FunPay account, Telegram bot, payment event, or
customer delivery has been exercised.

## Commands

```bash
python -m unittest discover -s tests -v
python -m compileall -q app funpay-cardinal
node --check app.js
```

The first command is intentionally usable before installing optional SDKs. The
production service imports `aiogram` and `FunPayAPI`, so a full service start
requires `pip install -r requirements.txt` and real environment values.

## Automated coverage

| Area | Smoke coverage | Release gate |
|---|---|---|
| Inventory | Add, case-insensitive lot reservation, empty lot, JSON validation, backup file | Pass |
| Python syntax | `app/` and `funpay-cardinal/` source parsing | Pass |
| Frontend syntax | `node --check app.js` | Pass when Node.js is available |
| Static assets | `index.html` references local CSS and JS | Pass |
| Runtime configuration | Required `.env.example` names | Pass |
| Seed data | `data/inventory.json` parses as an object | Pass |
| Admin notification | Prevent private `Bot._admin_ids` access in `process_order` | **Fail until fixed** |

## Release blockers found

1. `app/__main__.py:37` iterates `bot._admin_ids`, an internal attribute that
   `aiogram.Bot` does not expose. A successful order will therefore fail while
   notifying administrators. The function already receives `admin_ids`; it must
   use that explicit argument.
2. The browser storefront in `app.js` creates local demo orders in
   `localStorage`; it is not evidence of a real payment, FunPay webhook, or
   protected digital delivery. The production API and payment path must be
   tested separately.
3. No automated test currently has permission to use a real FunPay account or
   Telegram bot. A release candidate needs a sandbox/test account or a manual
   staging run with credentials supplied outside Git.

## Manual/staging matrix

Run these checks only on a disposable account and isolated inventory:

1. Start the service with a fresh `DATA_DIR`; confirm it refuses missing
   `TELEGRAM_BOT_TOKEN`, `FUNPAY_GOLDEN_KEY`, or `TELEGRAM_ADMIN_IDS`.
2. Log into the Telegram admin bot; verify `/status`, `/inventory`, and `/add`
   reject non-admin users and work for an allow-listed administrator.
3. Create one FunPay order for a lot with one inventory item; verify exactly one
   item is delivered, one admin notification is sent, and a repeat event does
   not deliver a second item.
4. Create an order for an empty/unknown lot; verify the buyer gets a clear
   failure message and each admin is notified.
5. Restart the process after delivery; verify inventory and audit evidence are
   durable and no duplicate delivery occurs.
6. Open the storefront at mobile and desktop widths; verify filters, order
   history, error/loading states, and that no UI action claims payment when no
   backend confirmation exists.
7. Rotate or revoke the FunPay key and Telegram token after the staging run;
   confirm no credential is present in Git history, logs, screenshots, or
   generated release archives.

## Not verified here

- FunPay API compatibility, event semantics, rate limits, or account bans.
- Telegram polling and admin messages with a live bot.
- Real payment confirmation and webhook authenticity.
- Digital goods secrecy, replay protection, or chargeback handling.
- Docker/Windows installation on a clean machine.
