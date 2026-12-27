import json
import os
from pathlib import Path
from typing import Any


class Inventory:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write({})

    def counts(self) -> dict[str, int]:
        return {key: len(items) for key, items in self._read().items()}

    def add(self, lot_key: str, gift: str) -> int:
        data = self._read()
        data.setdefault(lot_key, []).append(gift)
        self._write(data)
        return len(data[lot_key])

    def reserve_for_lot(self, lot_description: str) -> tuple[str, str] | None:
        data = self._read()
        description = lot_description.casefold()
        matching_key = next(
            (
                key
                for key, items in data.items()
                if key.casefold() in description and items
            ),
            None,
        )
        if matching_key is None:
            return None
        gift = data[matching_key].pop(0)
        self._write(data)
        return matching_key, gift

    def _read(self) -> dict[str, list[str]]:
        with self.path.open("r", encoding="utf-8") as file:
            raw: Any = json.load(file)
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
        if self.path.exists():
            os.replace(self.path, backup_path)
        os.replace(temporary_path, self.path)

