# Release Notes

## Degraded startup — unreleased

- Made aiogram, FunPayAPI and python-dotenv optional at import time.
- Added a stdlib `.env` fallback parser and lazy worker imports.
- Kept SQLite API/static serving online when worker packages, credentials or
  FunPay DNS/network startup are unavailable, with explicit degraded health.
- Added mode-selection, fallback-parser, health and minimal-import tests.

## Backend foundation — unreleased

- Replaced runtime inventory JSON writes with SQLite persistence.
- Added durable orders, inventory items and delivery attempts with a schema migration marker.
- Added idempotent processing by FunPay order ID and atomic inventory reservation.
- Added delivery retry/backoff configuration and rollback on failed sends.
- Fixed successful-order admin notification to use the explicit admin ID set.
- Added storage regression tests. Live FunPay/Telegram delivery is not verified yet.

## Bootstrap

Создана начальная структура документации FunPay Commerce OS. Продуктовый код и релизный стек ещё не определены.

## Release-ops baseline (draft)

Added a reproducible release baseline for the root worker: CI compilation,
release-ops lint/tests, pinned development dependencies, a root Docker image,
unprivileged runtime, data volume, and a local configuration/filesystem
readiness check. This is operational scaffolding only; it does not make the
browser storefront a real payment system or verify live FunPay/Telegram access.
See `docs/RELEASE_RUNBOOK.md`.
