"""Small durable ledger used to make FunPay deliveries idempotent."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Literal

OrderState = Literal["processing", "delivered", "failed", "out_of_stock"]


class OrderLedger:
    """Persist order state so repeated FunPay events never double-deliver.

    FunPay can emit the same paid order more than once after reconnecting. A
    short processing lease lets a crashed/stuck attempt be retried while still
    preventing concurrent handlers from consuming two inventory items.
    """

    def __init__(self, path: Path, processing_lease_seconds: int = 300) -> None:
        if processing_lease_seconds <= 0:
            raise ValueError("processing_lease_seconds должен быть положительным")
        self.path = path
        self.processing_lease_seconds = processing_lease_seconds
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            if not self.path.exists():
                self._write({})

    def get(self, order_id: str) -> dict[str, Any] | None:
        with self._lock:
            return self._read().get(str(order_id))

    def begin(self, order_id: str) -> tuple[bool, dict[str, Any] | None]:
        """Claim an order for processing.

        Returns ``(True, record)`` for a new/stale claim and ``(False, record)``
        when the order is already delivered or actively being processed.
        """
        key = str(order_id)
        now = time.time()
        with self._lock:
            data = self._read()
            existing = data.get(key)
            if existing:
                status = existing.get("status")
                try:
                    updated_at = float(existing.get("updated_at", 0))
                except (TypeError, ValueError):
                    # A partially written/old record is stale and may be
                    # reclaimed after restart instead of crashing the worker.
                    updated_at = 0
                if status == "delivered":
                    return False, existing
                if status == "processing" and now - updated_at < self.processing_lease_seconds:
                    return False, existing
                try:
                    attempts = int(existing.get("attempts", 0)) + 1
                except (TypeError, ValueError):
                    attempts = 1
            else:
                attempts = 1
            record = {
                "status": "processing",
                "attempts": attempts,
                "updated_at": now,
            }
            data[key] = record
            self._write(data)
            return True, record

    def update(self, order_id: str, status: OrderState, **fields: Any) -> dict[str, Any]:
        key = str(order_id)
        with self._lock:
            data = self._read()
            current = dict(data.get(key, {}))
            current.update(fields)
            current["status"] = status
            current["updated_at"] = time.time()
            data[key] = current
            self._write(data)
            return current

    def _read(self) -> dict[str, dict[str, Any]]:
        try:
            with self.path.open("r", encoding="utf-8") as file:
                raw: Any = json.load(file)
        except (FileNotFoundError, json.JSONDecodeError) as error:
            backup = self.path.with_suffix(".bak")
            if not backup.exists():
                raise ValueError(f"Не удалось прочитать {self.path}") from error
            with backup.open("r", encoding="utf-8") as file:
                raw = json.load(file)
        if not isinstance(raw, dict):
            raise ValueError("Файл order_ledger.json должен содержать объект")
        return {str(key): value for key, value in raw.items() if isinstance(value, dict)}

    def _write(self, data: dict[str, dict[str, Any]]) -> None:
        temporary_path = self.path.with_suffix(".tmp")
        backup_path = self.path.with_suffix(".bak")
        temporary_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        backup_path.write_text(temporary_path.read_text(encoding="utf-8"), encoding="utf-8")
        os.replace(temporary_path, self.path)
        try:
            self.path.chmod(0o600)
            backup_path.chmod(0o600)
        except OSError:
            pass
