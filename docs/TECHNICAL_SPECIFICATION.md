# Technical Specification

## MVP implemented

- Адаптивная витрина цифровых товаров.
- Категории каталога: валюта, предметы, аккаунты.
- Создание демо-заказа с идентификатором.
- Операционная панель с количеством заказов и выручкой.
- История последних заказов в браузере.
- Прототип автоматических действий после оплаты.

## Production requirements

- Backend API и база данных.
- Реальные статусы оплаты и webhooks.
- Защищённая выдача цифрового товара.
- Роли владельцев и аудит действий.
- Тесты, CI и защищённая `main`.

## Secure storefront slice

- `GET /health` reports SQLite storage and explicitly reports
  `payments: not_configured` until a verified provider exists.
- `GET /api/v1/catalog` reads active products and prices from SQLite.
- `GET /api/v1/orders` and `GET /api/v1/orders/{id}` require
  `Authorization: Bearer <ADMIN_API_TOKEN>` and never expose gift/reservation
  secrets.
- `POST /api/v1/orders` is deliberately disabled with
  `payment_not_configured`; browser clicks cannot mark an order paid.
- The browser renders only validated API responses and uses DOM text nodes for
  dynamic values. It does not use localStorage for prices, statuses, or orders.
