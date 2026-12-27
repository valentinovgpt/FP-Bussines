import json
import tempfile
import unittest
from pathlib import Path

from app.inventory import Inventory
from app.order_ledger import OrderLedger


class InventoryTests(unittest.TestCase):
    def test_reserve_many_is_atomic_when_stock_is_short(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            inventory = Inventory(Path(directory) / "inventory.json")
            inventory.add("coins", "A")
            inventory.add("coins", "B")

            self.assertIsNone(inventory.reserve_many_for_lot("Coins x3", 3))
            self.assertEqual(inventory.counts(), {"coins": 2})

    def test_release_returns_items_to_front_of_lot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            inventory = Inventory(Path(directory) / "inventory.json")
            inventory.add("coins", "old")
            lot, gifts = inventory.reserve_many_for_lot("coins", 1)  # type: ignore[misc]
            inventory.release_many(lot, gifts)
            self.assertEqual(inventory.reserve_for_lot("coins"), ("coins", "old"))

    def test_corrupt_primary_recovers_from_backup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inventory.json"
            inventory = Inventory(path)
            inventory.add("coins", "A")
            path.write_text("not json", encoding="utf-8")
            self.assertEqual(inventory.counts(), {"coins": 1})


class OrderLedgerTests(unittest.TestCase):
    def test_claim_is_idempotent_until_delivery(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            ledger = OrderLedger(Path(directory) / "orders.json")
            claimed, _ = ledger.begin("order-1")
            self.assertTrue(claimed)
            claimed, record = ledger.begin("order-1")
            self.assertFalse(claimed)
            self.assertEqual(record["status"], "processing")
            ledger.update("order-1", "delivered")
            claimed, record = ledger.begin("order-1")
            self.assertFalse(claimed)
            self.assertEqual(record["status"], "delivered")

    def test_ledger_writes_json(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "orders.json"
            ledger = OrderLedger(path)
            ledger.update("order-1", "failed", error="network")
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["order-1"]["error"], "network")


    def test_malformed_processing_record_is_reclaimed_after_restart(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "orders.json"
            path.write_text(
                '{"order-1":{"status":"processing","updated_at":"not-a-time","attempts":"old"}}',
                encoding="utf-8",
            )
            ledger = OrderLedger(path)
            claimed, record = ledger.begin("order-1")
            self.assertTrue(claimed)
            self.assertEqual(record["status"], "processing")
            self.assertEqual(record["attempts"], 1)


if __name__ == "__main__":
    unittest.main()
