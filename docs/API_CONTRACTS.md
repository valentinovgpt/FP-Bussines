# API Contracts

The first server-owned HTTP contract is available from `app/http_api.py`.
The API is intentionally conservative: a browser request cannot mark an order
as paid or start fulfilment. A future verified FunPay/payment event adapter is
responsible for creating and advancing orders.

Base path: `/api/v1`.

## `GET /health`

Public readiness response:

```json
{
  "status": "ok",
  "service": "funpay-commerce-os",
  "storage": "sqlite",
  "payments": "not_configured",
  "fulfilment": "funpay_worker"
}
```

`payments: not_configured` is deliberate and must not be interpreted as a
successful payment.

When worker dependencies or network startup are unavailable, the response also
contains `status: degraded`, `worker_online: false`, `worker_offline: true`,
and a non-secret `worker_reason`. The API and static serving remain available;
this state does not enable order creation.

## `GET /api/v1/catalog`

Public, server-owned catalog read. Prices and active state come from SQLite;
the browser must not use local storage or hard-coded values for them.

```json
{
  "source": "sqlite",
  "items": [
    {
      "id": "currency-1",
      "category": "currency",
      "name": "Игровая валюта",
      "description": "Быстрая выдача после оплаты",
      "price_minor": 24900,
      "currency": "RUB",
      "active": 1
    }
  ]
}
```

## `GET /api/v1/orders`

Owner-only. Requires `Authorization: Bearer <ADMIN_API_TOKEN>`.
Returns server-owned statuses and excludes reservation tokens and gift values.

```json
{ "orders": [{ "id": "fp-1", "status": "received", "created_at": "..." }] }
```

## `GET /api/v1/orders/{id}`

Owner-only with the same bearer token. Returns one order or `404`.

## `POST /api/v1/orders`

Returns `501 payment_not_configured`. The endpoint is reserved for a future
verified payment/FunPay event adapter. It must not accept a browser click as
proof of payment, and it must not return `paid` or `delivered` on its own.

## Error shape

Errors are JSON objects with a stable `error` code and human-readable
`message`, for example `admin_auth_required`, `order_not_found`, and
`payment_not_configured`.

## Static storefront assets

The same HTTP server exposes only these tracked assets:

- `GET /` and `GET /index.html` → `text/html`
- `GET /app.js` → `text/javascript`
- `GET /styles.css` → `text/css`

The paths are an explicit allow-list; request paths are not joined to the
filesystem. Unknown and traversal-like paths return the normal JSON `404`.
