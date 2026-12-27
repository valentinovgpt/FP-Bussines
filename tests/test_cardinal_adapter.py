from pathlib import Path\n\nimport pytest\n\nfrom app.cardinal_adapter import record_cardinal_delivery\nfrom app.inventory import Inventory\n\n\ndef _store(tmp_path: Path):\n    return Inventory(tmp_path / "store.db").store\n\n\ndef test_cardinal_delivery_is_idempotent_and_does_not_consume_inventory(tmp_path):\n    store = _store(tmp_path)\n    first = record_cardinal_delivery(\n        store,\n        order_id=" fp-1 ",\n        description="currency-100",\n        buyer_username="buyer",\n        success=True,\n    )\n    second = record_cardinal_delivery(\n        store,\n        order_id="fp-1",\n        description="changed description",\n        buyer_username="other",\n        success=True,\n    )\n\n    assert first == type(first)("fp-1", True, "delivered")\n    assert second == type(second)("fp-1", False, "delivered")\n    assert store.get_order("fp-1")["description"] == "currency-100"\n\n\ndef test_cardinal_failure_is_recorded_and_can_be_retried(tmp_path):\n    store = _store(tmp_path)\n    failed = record_cardinal_delivery(\n        store,\n        order_id="fp-2",\n        description="items",\n        buyer_username="buyer",\n        success=False,\n        error="send failed",\n    )\n    retried = record_cardinal_delivery(\n        store,\n        order_id="fp-2",\n        description="items",\n        buyer_username="buyer",\n        success=True,\n    )\n\n    assert failed.status == "failed"\n    assert retried.recorded is True\n    assert retried.status == "delivered"\n    assert store.get_order("fp-2")["attempt_count"] == 2\n\n\n@pytest.mark.parametrize("field", ["order_id", "description", "buyer_username"])\ndef test_cardinal_adapter_rejects_missing_identity(tmp_path, field):\n    values = {"order_id": "id", "description": "lot", "buyer_username": "buyer"}\n    values[field] = "  "\n    with pytest.raises(ValueError):\n        record_cardinal_delivery(store=_store(tmp_path), success=True, **values)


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
