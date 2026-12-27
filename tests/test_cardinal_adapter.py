from pathlib import Path

import pytest

from app.cardinal_adapter import record_cardinal_delivery
from app.inventory import Inventory


def _store(tmp_path: Path):
    return Inventory(tmp_path / "store.db").store


def test_cardinal_delivery_is_idempotent_and_does_not_consume_inventory(tmp_path):
    store = _store(tmp_path)
    first = record_cardinal_delivery(
        store,
        order_id=" fp-1 ",
        description="currency-100",
        buyer_username="buyer",
        success=True,
    )
    second = record_cardinal_delivery(
        store,
        order_id="fp-1",
        description="changed description",
        buyer_username="other",
        success=True,
    )

    assert first == type(first)("fp-1", True, "delivered")
    assert second == type(second)("fp-1", False, "delivered")
    assert store.get_order("fp-1")["description"] == "currency-100"


def test_cardinal_failure_is_recorded_and_can_be_retried(tmp_path):
    store = _store(tmp_path)
    failed = record_cardinal_delivery(
        store,
        order_id="fp-2",
        description="items",
        buyer_username="buyer",
        success=False,
        error="send failed",
    )
    retried = record_cardinal_delivery(
        store,
        order_id="fp-2",
        description="items",
        buyer_username="buyer",
        success=True,
    )

    assert failed.status == "failed"
    assert retried.recorded is True
    assert retried.status == "delivered"
    assert store.get_order("fp-2")["attempt_count"] == 2


@pytest.mark.parametrize("field", ["order_id", "description", "buyer_username"])
def test_cardinal_adapter_rejects_missing_identity(tmp_path, field):
    values = {"order_id": "id", "description": "lot", "buyer_username": "buyer"}
    values[field] = "  "
    with pytest.raises(ValueError):
        record_cardinal_delivery(store=_store(tmp_path), success=True, **values)


def test_cardinal_cannot_take_over_an_active_worker_reservation(tmp_path):
    store = _store(tmp_path)
    store.add_inventory("items", "gift-code")
    store.ensure_order("fp-root", "items", "buyer")
    reservation = store.reserve_for_order("fp-root", "items")
    assert reservation is not None

    with pytest.raises(RuntimeError, match="delivery"):
        record_cardinal_delivery(
            store,
            order_id="fp-root",
            description="items",
            buyer_username="buyer",
            success=True,
        )

    assert store.get_order("fp-root")["status"] == "reserved"
    assert store.counts() == {}
