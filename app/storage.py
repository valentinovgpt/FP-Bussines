"""SQLite persistence for orders, inventory, and delivery attempts.

The store deliberately keeps the persistence API small so the FunPay worker and
the Telegram admin bot use the same source of truth.  External delivery is not
transactional, therefore an order can remain in ``reserved``/``delivering``
when the process dies during a send and must be reconciled instead of silently
consuming another inventory item.
"""

from __future__ import annotations
from contextlib import closing

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class Reservation:
    order_id: str
    item_id: int
    lot_key: str
    gift: str
    token: str


class SQLiteStore:
    """Durable order and inventory store backed by one SQLite database."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            with connection:
                connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS schema_migrations (
                        version INTEGER PRIMARY KEY,
                        applied_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS inventory_items (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        lot_key TEXT NOT NULL CHECK (length(trim(lot_key)) > 0),
                        gift TEXT NOT NULL CHECK (length(gift) > 0),
                        status TEXT NOT NULL CHECK (status IN ('available', 'reserved', 'delivered')),
                        reservation_token TEXT,
                        reserved_order_id TEXT,
                        reserved_at TEXT,
                        delivered_at TEXT,
                        created_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS orders (
                        id TEXT PRIMARY KEY,
                        description TEXT NOT NULL,
                        buyer_username TEXT NOT NULL,
                        status TEXT NOT NULL CHECK (
                            status IN ('received', 'reserved', 'delivering', 'delivered', 'out_of_stock', 'failed')
                        ),
                        lot_key TEXT,
                        inventory_item_id INTEGER REFERENCES inventory_items(id),
                        reservation_token TEXT,
                        attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
                        last_error TEXT,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS delivery_attempts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        order_id TEXT NOT NULL REFERENCES orders(id),
                        attempt_no INTEGER NOT NULL CHECK (attempt_no > 0),
                        status TEXT NOT NULL CHECK (status IN ('started', 'succeeded', 'failed')),
                        error TEXT,
                        created_at TEXT NOT NULL,
                        finished_at TEXT,
                        UNIQUE(order_id, attempt_no)
                    );

                    CREATE TABLE IF NOT EXISTS catalog_items (
                        id TEXT PRIMARY KEY,
                        category TEXT NOT NULL CHECK (length(trim(category)) > 0),
                        name TEXT NOT NULL CHECK (length(trim(name)) > 0),
                        description TEXT NOT NULL,
                        price_minor INTEGER NOT NULL CHECK (price_minor >= 0),
                        currency TEXT NOT NULL CHECK (length(trim(currency)) > 0),
                        active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );

                    CREATE INDEX IF NOT EXISTS idx_inventory_available_lot
                        ON inventory_items(status, lot_key, id);
                    CREATE INDEX IF NOT EXISTS idx_delivery_attempts_order
                        ON delivery_attempts(order_id, attempt_no);
                    """
                )
                connection.execute(
                    "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                    (1, utc_now()),
                )
                self._seed_catalog(connection)
                connection.execute(
                    "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                    (2, utc_now()),
                )

    @staticmethod
    def _seed_catalog(connection: sqlite3.Connection) -> None:
        """Seed the initial catalog once; prices remain server-owned in SQLite."""

        row = connection.execute("SELECT COUNT(*) AS count FROM catalog_items").fetchone()
        if row is None or int(row["count"]) > 0:
            return
        now = utc_now()
        items = (
            ("currency-1", "currency", "Игровая валюта", "Быстрая выдача после оплаты", 24900, "RUB"),
            ("items-2", "items", "Редкий предмет", "Проверенный товар в наличии", 79900, "RUB"),
            ("accounts-3", "accounts", "Игровой аккаунт", "Безопасная передача данных", 149000, "RUB"),
            ("currency-4", "currency", "Пакет валюты Pro", "Выгодный набор для постоянных клиентов", 59900, "RUB"),
            ("items-5", "items", "Премиум-набор", "Моментальная автоматическая выдача", 119000, "RUB"),
            ("accounts-6", "accounts", "Стартовый аккаунт", "Готов к игре сразу после покупки", 99000, "RUB"),
        )
        connection.executemany(
            """
            INSERT INTO catalog_items(
                id, category, name, description, price_minor, currency, active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            [item + (now, now) for item in items],
        )

    def list_catalog(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as connection:
            with connection:
                rows = connection.execute(
                    """
                    SELECT id, category, name, description, price_minor, currency, active,
                           created_at, updated_at
                    FROM catalog_items
                    WHERE active = 1
                    ORDER BY id
                    """
                ).fetchall()
        return [dict(row) for row in rows]

    def list_orders(self, limit: int = 100) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 500))
        with closing(self._connect()) as connection:
            with connection:
                rows = connection.execute(
                    """
                    SELECT id, description, buyer_username, status, lot_key,
                           attempt_count, last_error, created_at, updated_at
                    FROM orders
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        return [dict(row) for row in rows]

    def counts(self) -> dict[str, int]:
        with closing(self._connect()) as connection:
            with connection:
                rows = connection.execute(
                    "SELECT lot_key, COUNT(*) AS count FROM inventory_items "
                    "WHERE status = 'available' GROUP BY lot_key ORDER BY lot_key"
                ).fetchall()
        return {str(row["lot_key"]): int(row["count"]) for row in rows}

    def add_inventory(self, lot_key: str, gift: str) -> int:
        lot_key = lot_key.strip()
        gift = gift.strip()
        if not lot_key or not gift:
            raise ValueError("lot_key и gift не могут быть пустыми")
        with closing(self._connect()) as connection:
            with connection:
                connection.execute(
                    "INSERT INTO inventory_items(lot_key, gift, status, created_at) VALUES (?, ?, 'available', ?)",
                    (lot_key, gift, utc_now()),
                )
                row = connection.execute(
                    "SELECT COUNT(*) AS count FROM inventory_items WHERE lot_key = ? AND status = 'available'",
                    (lot_key,),
                ).fetchone()
        return int(row["count"])

    def ensure_order(self, order_id: str, description: str, buyer_username: str) -> bool:
        order_id = order_id.strip()
        if not order_id:
            raise ValueError("order_id не может быть пустым")
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO orders(
                        id, description, buyer_username, status, created_at, updated_at
                    ) VALUES (?, ?, ?, 'received', ?, ?)
                    """,
                    (order_id, description, buyer_username, now, now),
                )
        return cursor.rowcount == 1

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as connection:
            with connection:
                row = connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return dict(row) if row else None

    def reserve_for_order(self, order_id: str, lot_description: str) -> Reservation | None:
        """Atomically reserve one available matching item for an order.

        Existing reservations are returned unchanged, making repeated event
        delivery idempotent and preventing a second item from being consumed.
        """

        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                order = connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
                if order is None:
                    raise KeyError(f"Не найден заказ {order_id}")
                if order["status"] == "delivered":
                    connection.commit()
                    return None
                if order["inventory_item_id"] is not None and order["reservation_token"]:
                    item = connection.execute(
                        "SELECT * FROM inventory_items WHERE id = ?", (order["inventory_item_id"],)
                    ).fetchone()
                    if item is not None and item["status"] == "reserved":
                        connection.commit()
                        return Reservation(
                            order_id, int(item["id"]), str(item["lot_key"]), str(item["gift"]), str(item["reservation_token"])
                        )

                description = lot_description.casefold()
                item = connection.execute(
                    """
                    SELECT * FROM inventory_items
                    WHERE status = 'available'
                      AND lower(lot_key) <> ''
                      AND instr(?, lower(lot_key)) > 0
                    ORDER BY id
                    LIMIT 1
                    """,
                    (description,),
                ).fetchone()
                now = utc_now()
                if item is None:
                    connection.execute(
                        "UPDATE orders SET status = 'out_of_stock', updated_at = ? WHERE id = ?",
                        (now, order_id),
                    )
                    connection.commit()
                    return None

                token = uuid.uuid4().hex
                connection.execute(
                    """
                    UPDATE inventory_items
                    SET status = 'reserved', reservation_token = ?, reserved_order_id = ?, reserved_at = ?
                    WHERE id = ? AND status = 'available'
                    """,
                    (token, order_id, now, item["id"]),
                )
                connection.execute(
                    """
                    UPDATE orders
                    SET status = 'reserved', lot_key = ?, inventory_item_id = ?, reservation_token = ?,
                        last_error = NULL, updated_at = ?
                    WHERE id = ?
                    """,
                    (item["lot_key"], item["id"], token, now, order_id),
                )
                connection.commit()
                return Reservation(order_id, int(item["id"]), str(item["lot_key"]), str(item["gift"]), token)

    def begin_delivery_attempt(self, order_id: str) -> int:
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute("SELECT attempt_count FROM orders WHERE id = ?", (order_id,)).fetchone()
                if row is None:
                    raise KeyError(f"Не найден заказ {order_id}")
                attempt_no = int(row["attempt_count"]) + 1
                now = utc_now()
                cursor = connection.execute(
                    "INSERT INTO delivery_attempts(order_id, attempt_no, status, created_at) VALUES (?, ?, 'started', ?)",
                    (order_id, attempt_no, now),
                )
                connection.execute(
                    "UPDATE orders SET status = 'delivering', attempt_count = ?, updated_at = ? WHERE id = ?",
                    (attempt_no, now, order_id),
                )
                connection.commit()
                return int(cursor.lastrowid)

    def finish_delivery_attempt(self, attempt_id: int, status: str, error: str | None = None) -> None:
        if status not in {"succeeded", "failed"}:
            raise ValueError("Недопустимый статус попытки доставки")
        with closing(self._connect()) as connection:
            with connection:
                connection.execute(
                    "UPDATE delivery_attempts SET status = ?, error = ?, finished_at = ? WHERE id = ?",
                    (status, error, utc_now(), attempt_id),
                )

    def commit_delivery(self, order_id: str, token: str) -> bool:
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                item = connection.execute(
                    "SELECT id, status FROM inventory_items WHERE reserved_order_id = ? AND reservation_token = ?",
                    (order_id, token),
                ).fetchone()
                if item is None:
                    existing = connection.execute("SELECT status FROM orders WHERE id = ?", (order_id,)).fetchone()
                    connection.commit()
                    return bool(existing and existing["status"] == "delivered")
                connection.execute(
                    "UPDATE inventory_items SET status = 'delivered', delivered_at = ? WHERE id = ?",
                    (now, item["id"]),
                )
                connection.execute(
                    "UPDATE orders SET status = 'delivered', updated_at = ? WHERE id = ? AND reservation_token = ?",
                    (now, order_id, token),
                )
                connection.commit()
                return True

    def record_external_delivery(
        self,
        order_id: str,
        *,
        success: bool,
        error: str | None = None,
        source: str = "external",
    ) -> bool:
        """Record a delivery performed by a verified external adapter.

        FunPay Cardinal owns the actual buyer message and product file. This
        method records that result in the same order ledger without reserving
        or consuming a second SQLite inventory item. Repeated callbacks are
        idempotent once the order is delivered.
        """

        if not source.strip():
            raise ValueError("source не может быть пустым")
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                order = connection.execute(
                    "SELECT status, attempt_count FROM orders WHERE id = ?", (order_id,)
                ).fetchone()
                if order is None:
                    raise KeyError(f"Не найден заказ {order_id}")
                if order["status"] == "delivered":
                    connection.commit()
                    return False

                attempt_no = int(order["attempt_count"]) + 1
                now = utc_now()
                attempt_status = "succeeded" if success else "failed"
                connection.execute(
                    """
                    INSERT INTO delivery_attempts(
                        order_id, attempt_no, status, error, created_at, finished_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (order_id, attempt_no, attempt_status, error, now, now),
                )
                next_status = "delivered" if success else "failed"
                connection.execute(
                    """
                    UPDATE orders
                    SET status = ?, attempt_count = ?, last_error = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (next_status, attempt_no, None if success else (error or source)[:2000], now, order_id),
                )
                connection.commit()
                return True

    def rollback_reservation(self, order_id: str, token: str, error: str) -> None:
        now = utc_now()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    """
                    UPDATE inventory_items
                    SET status = 'available', reservation_token = NULL, reserved_order_id = NULL, reserved_at = NULL
                    WHERE reserved_order_id = ? AND reservation_token = ? AND status = 'reserved'
                    """,
                    (order_id, token),
                )
                connection.execute(
                    "UPDATE orders SET status = 'failed', last_error = ?, updated_at = ? WHERE id = ?",
                    (error[:2000], now, order_id),
                )
                connection.commit()

    def import_legacy_json(self, path: Path) -> int:
        """Import the old ``data/inventory.json`` once, without overwriting rows."""

        legacy_path = Path(path)
        if not legacy_path.exists():
            return 0
        with legacy_path.open("r", encoding="utf-8") as file:
            raw: Any = json.load(file)
        if not isinstance(raw, dict):
            raise ValueError("Старый файл inventory.json должен содержать объект")
        with closing(self._connect()) as connection:
            with connection:
                existing = connection.execute("SELECT COUNT(*) AS count FROM inventory_items").fetchone()
                if int(existing["count"]) > 0:
                    return 0
                imported = 0
                for lot_key, gifts in raw.items():
                    if not isinstance(gifts, list) or not str(lot_key).strip():
                        continue
                    for gift in gifts:
                        if str(gift).strip():
                            connection.execute(
                                "INSERT INTO inventory_items(lot_key, gift, status, created_at) VALUES (?, ?, 'available', ?)",
                                (str(lot_key).strip(), str(gift).strip(), utc_now()),
                            )
                            imported += 1
        return imported
