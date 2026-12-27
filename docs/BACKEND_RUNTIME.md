# Backend runtime

## Order delivery

`app/__main__.py` consumes FunPay `NEW_ORDER` events and uses
`app/order_ledger.py` to claim each order by its FunPay ID. Repeated events for
an already delivered order are ignored. A crashed `processing` claim can be
retried after `ORDER_PROCESSING_LEASE_SECONDS`.

Inventory is reserved atomically under a process lock. If the FunPay message
cannot be sent, all reserved items are returned to `inventory.json` and the
order is marked `failed` for an operator to inspect.

## Persistent files

- `DATA_DIR/inventory.json` — digital goods, one string per item.
- `DATA_DIR/orders.json` — delivery status and the reserved goods needed for
  safe retry/recovery.

Keep `DATA_DIR` private and backed up. Both files can contain customer goods;
do not commit them to Git or expose them through a web server.

## HTTP API

The worker starts a small standard-library HTTP server alongside FunPay and
Telegram:

- `GET /health` returns `{"status":"ok"}`.
- `GET /api/products` returns the sanitized `PRODUCT_CATALOG_JSON` array. If
  the variable is unset, it returns `[]`; malformed configuration returns 503.
- `POST /api/orders` always returns 409. Browser JavaScript cannot create an
  order or mark payment as complete. The buyer must pay through FunPay, whose
  verified event is the only delivery trigger.

`WEB_HOST` defaults to `127.0.0.1`. Set it to `0.0.0.0` only behind an
authenticated reverse proxy or a protected network.
