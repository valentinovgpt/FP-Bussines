"""Configurable cheque-rate calculation.

The rate book is intentionally independent from Telegram and FunPay so it can be
used by a future HTTP/API layer as well. Amounts are represented with Decimal to
avoid floating-point drift in money calculations.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

MONEY_QUANT = Decimal("0.01")


@dataclass(frozen=True)
class RateRange:
    key: str
    label: str
    minimum: int
    maximum: int | None
    coefficient: Decimal = Decimal("1")
    manual_course: Decimal | None = None
    markup: Decimal = Decimal("0")

    def contains(self, amount: Decimal) -> bool:
        return amount >= self.minimum and (
            self.maximum is None or amount <= self.maximum
        )

    def serializable(self) -> dict[str, Any]:
        value = asdict(self)
        for field in ("coefficient", "manual_course", "markup"):
            if value[field] is not None:
                value[field] = str(value[field])
        return value


@dataclass(frozen=True)
class Calculation:
    amount: Decimal
    net_amount: Decimal
    range_key: str
    range_label: str
    course: Decimal
    total: Decimal
    mode: str


DEFAULT_RANGES = (
    RateRange("100_999", "100-999", 100, 999),
    RateRange("1000_4999", "1 000-4 999", 1_000, 4_999, Decimal("0.905")),
    RateRange("5000_9999", "5 000-9 999", 5_000, 9_999, Decimal("0.915")),
    RateRange("10000_29999", "10 000-29 999", 10_000, 29_999, Decimal("0.94")),
    RateRange("30000_49999", "30 000-49 999", 30_000, 49_999, Decimal("0.94")),
    RateRange("50000_plus", "50 000+", 50_000, None, Decimal("0.94")),
)


def _decimal(value: Any, field: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"{field} ������ ���� �᫮�") from exc
    if not result.is_finite():
        raise ValueError(f"{field} ������ ���� ������ �᫮�")
    return result


class RateBook:
    """Persistent range configuration and calculation engine."""

    def __init__(
        self,
        path: Path,
        *,
        base_value: Decimal = Decimal("93"),
        phantom_adjustment: Decimal = Decimal("5"),
    ) -> None:
        self.path = path
        self.base_value = _decimal(base_value, "base_value")
        self.phantom_adjustment = _decimal(phantom_adjustment, "phantom_adjustment")
        self.mode = "formula"
        self.ranges: dict[str, RateRange] = {item.key: item for item in DEFAULT_RANGES}
        if self.path.exists():
            self._load()
        else:
            self.save()

    def calculate(self, amount: Decimal | int | str, volume: Decimal | int | str | None = None) -> Calculation:
        requested = _decimal(amount, "�㬬�")
        selected_volume = requested if volume is None else _decimal(volume, "����")
        if requested < 100:
            raise ValueError("�������쭠� �㬬� ��� ����� - 100 RUB")
        if selected_volume < 100:
            raise ValueError("���� ������ ���� �� ����� 100 RUB")
        rate_range = self._find_range(selected_volume)
        if self.mode == "manual" and rate_range.manual_course is not None:
            course = rate_range.manual_course
        else:
            if rate_range.coefficient <= 0:
                raise ValueError(f"��� ��������� {rate_range.key} ����� ������ �����樥��")
            course = self.base_value / rate_range.coefficient
        course += rate_range.markup
        net_amount = max(Decimal("0"), requested - self.phantom_adjustment)
        total = (net_amount * course).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
        return Calculation(
            amount=requested,
            net_amount=net_amount,
            range_key=rate_range.key,
            range_label=rate_range.label,
            course=course.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
            total=total,
            mode=self.mode,
        )

    def update_range(
        self,
        key: str,
        *,
        coefficient: Decimal | int | str | None = None,
        manual_course: Decimal | int | str | None = None,
        markup: Decimal | int | str | None = None,
    ) -> RateRange:
        if key not in self.ranges:
            raise ValueError(f"��������� ��������: {key}")
        current = self.ranges[key]
        updated = RateRange(
            key=current.key,
            label=current.label,
            minimum=current.minimum,
            maximum=current.maximum,
            coefficient=current.coefficient if coefficient is None else _decimal(coefficient, "coefficient"),
            manual_course=current.manual_course if manual_course is None else _decimal(manual_course, "manual_course"),
            markup=current.markup if markup is None else _decimal(markup, "markup"),
        )
        if updated.coefficient <= 0:
            raise ValueError("�����樥�� ������ ���� ����� ���")
        self.ranges[key] = updated
        self.save()
        return updated

    def set_mode(self, mode: str) -> None:
        normalized = mode.strip().casefold()
        if normalized not in {"formula", "manual"}:
            raise ValueError("����� ������ ���� formula ��� manual")
        self.mode = normalized
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "base_value": str(self.base_value),
            "phantom_adjustment": str(self.phantom_adjustment),
            "mode": self.mode,
            "ranges": [item.serializable() for item in self.ranges.values()],
        }
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        backup = self.path.with_suffix(self.path.suffix + ".bak")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if self.path.exists():
            os.replace(self.path, backup)
        os.replace(temporary, self.path)

    def _find_range(self, amount: Decimal) -> RateRange:
        for item in self.ranges.values():
            if item.contains(amount):
                return item
        raise ValueError("��� �⮩ �㬬� �������� �� ����஥�")

    def _load(self) -> None:
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"�� 㤠���� ������ ����ன�� ����: {self.path}") from exc
        if not isinstance(payload, dict):
            raise ValueError("���� rates.json ������ ᮤ�ঠ�� ��ꥪ�")
        self.base_value = _decimal(payload.get("base_value", self.base_value), "base_value")
        self.phantom_adjustment = _decimal(
            payload.get("phantom_adjustment", self.phantom_adjustment), "phantom_adjustment"
        )
        self.mode = str(payload.get("mode", self.mode)).casefold()
        if self.mode not in {"formula", "manual"}:
            raise ValueError("� rates.json 㪠��� ��������� ०��")
        raw_ranges = payload.get("ranges", [])
        if not isinstance(raw_ranges, list):
            raise ValueError("���� ranges � rates.json ������ ���� ���ᨢ��")
        loaded: dict[str, RateRange] = {}
        for raw in raw_ranges:
            if not isinstance(raw, dict) or "key" not in raw:
                raise ValueError("����� �������� ������ ���� ��ꥪ⮬ � key")
            key = str(raw["key"])
            if key not in self.ranges:
                continue
            default = self.ranges[key]
            loaded[key] = RateRange(
                key=default.key,
                label=default.label,
                minimum=default.minimum,
                maximum=default.maximum,
                coefficient=_decimal(raw.get("coefficient", default.coefficient), "coefficient"),
                manual_course=(
                    None
                    if raw.get("manual_course") in (None, "")
                    else _decimal(raw["manual_course"], "manual_course")
                ),
                markup=_decimal(raw.get("markup", default.markup), "markup"),
            )
        self.ranges.update(loaded)


