# Storefront API contract

The static storefront is safe to deploy without an API, but it does not pretend that a local click is a paid FunPay order. It reads the endpoints below when they are available.

## `GET /api/products`

Returns either an array or `{ "products": [] }`. Each product needs:

```json
{
  "id": "currency-basic",
  "type": "currency",
  "name": "Игровая валюта",
  "description": "Выдача после оплаты",
  "price": 249,
  "stock": 12,
  "icon": "◈"
}
```

`type` is `currency`, `items`, or `accounts`; `stock` may be `null` for an externally managed stock.

## `POST /api/orders`

Request:

```json
{ "product_id": "currency-basic", "buyer": "funpay_login", "quantity": 1 }
```

A successful response is an order object or `{ "order": { ... } }`. The storefront accepts `id` (or `order_id`), `name`, `price`, and `status` in the response.

The endpoint must perform payment/order validation and be idempotent on its own. The browser never marks an order as paid. The UI shows an error and keeps the checkout form open when the endpoint is unavailable or returns a non-2xx response.

## Demo mode

Appending `?demo=1` enables a clearly labelled local demo. Demo orders are stored only in this browser under `fco_orders`, are marked `Тестовый заказ`, and are never sent to FunPay. Do not use demo mode for production.
