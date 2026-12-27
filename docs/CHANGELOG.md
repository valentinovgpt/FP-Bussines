# Changelog

## 2026-12-27

- Выполнен аудит пустого репозитория.
- Добавлен README.
- Начата bootstrap-документация совместной разработки.

## Secure storefront contract

- Removed browser claims that an order is paid or automatically delivered.
- Added SQLite-backed catalog and a minimal HTTP API for health, catalog, and
  authenticated owner order reads.
- Disabled browser order creation until a verified FunPay/payment event adapter
  exists.
- Replaced unsafe localStorage HTML rendering with validated server responses and
  DOM text nodes.
## FunPay adapter

- Added the tracked Cardinal adapter and connected verified `NEW_ORDER` results to the shared SQLite order/delivery ledger.
- Added idempotent external-delivery recording and adapter smoke tests; the adapter never sends a second product.
