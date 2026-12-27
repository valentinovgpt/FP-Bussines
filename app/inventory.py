import json
import os
import threading
from pathlib import Path
from typing import Any


class Inventory:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            if not self.path.exists():
                self._write({})

    def counts(self) -> dict[str, int]:
        with self._lock:
            return {key: len(items) for key, items in self._read().items()}

    def add(self, lot_key: str, gift: str) -> int:
        lot_key = lot_key.strip()
        gift = gift.strip()
        if not lot_key:
            raise ValueError("Ключ лота не может быть пустым")
        if not gift:
            raise ValueError("Товар не может быть пустым")
        with self._lock:
            data = self._read()
            data.setdefault(lot_key, []).append(gift)
            self._write(data)
            return len(data[lot_key])

    def reserve_for_lot(self, lot_description: str) -> tuple[str, str] | None:
        reserved = self.reserve_many_for_lot(lot_description, 1)
        if reserved is None:
            return None
        lot_key, gifts = reserved
        return lot_key, gifts[0]

    def reserve_many_for_lot(
        self, lot_description: str, quantity: int
    ) -> tuple[str, list[str]] | None:
        if quantity <= 0:
            raise ValueError("Количество товара должно быть положительным")
        description = str(lot_description).casefold()
        with self._lock:
            data = self._read()
            matching_key = next(
                (
                    key
                    for key, items in data.items()
                    if key.casefold() in description and items
                ),
                None,
            )
            if matching_key is None or len(data[matching_key]) < quantity:
                return None
            gifts = data[matching_key][:quantity]
            del data[matching_key][:quantity]
            self._write(data)
            return matching_key, gifts

    def release(self, lot_key: str, gift: str) -> int:
        """Return a reserved item after a failed delivery.

        The operation is idempotent for a single call site only; callers should
        use an order ledger to avoid releasing the same reservation twice.
        """
        lot_key = lot_key.strip()
        gift = gift.strip()
        if not lot_key or not gift:
            raise ValueError("Ключ лота и товар обязательны")
        with self._lock:
            data = self._read()
            items = data.setdefault(lot_key, [])
            items.insert(0, gift)
            self._write(data)
            return len(items)

    def release_many(self, lot_key: str, gifts: list[str]) -> int:
        with self._lock:
            data = self._read()
            if not gifts:
                return len(data.get(lot_key, []))
            items = data.setdefault(lot_key.strip(), [])
            items[0:0] = [gift.strip() for gift in gifts]
            self._write(data)
            return len(items)

    def _read(self) -> dict[str, list[str]]:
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
            raise ValueError("Файл inventory.json должен содержать объект")
        return {
            str(key): [str(item) for item in items]
            for key, items in raw.items()
            if isinstance(items, list)
        }

    def _write(self, data: dict[str, list[str]]) -> None:
        temporary_path = self.path.with_suffix(".tmp")
        backup_path = self.path.with_suffix(".bak")
        encoded = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        temporary_path.write_text(encoded, encoding="utf-8")
        backup_path.write_text(encoded, encoding="utf-8")
        os.replace(temporary_path, self.path)
        try:
            self.path.chmod(0o600)
            backup_path.chmod(0o600)
        except OSError:
            # Windows ACLs do not always support POSIX modes; deployment must
            # still protect DATA_DIR with native filesystem permissions.
            pass

