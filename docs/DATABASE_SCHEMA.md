# Database Schema

Runtime worker storage uses SQLite at `DATA_DIR/store.db`.

## Tables

- `schema_migrations(version, applied_at)` — applied schema versions.
- `inventory_items` — one digital gift per row, with `available`, `reserved` or
  `delivered` state and the reservation token/order link.
- `orders` — FunPay order ID is the primary key and idempotency key. It stores
  the current lifecycle state, selected inventory item and last error.
- `delivery_attempts` — append-only attempt number and outcome for each order.

Reservations and order state changes are committed in SQLite transactions. An
external FunPay message cannot be part of the SQLite transaction; if delivery
is successful but the commit is ambiguous, the reservation is kept for manual
reconciliation rather than risking a duplicate delivery.

Legacy `data/inventory.json` is imported once when the database has no inventory
rows. Future schema changes must add a migration version and update this file.
