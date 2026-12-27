import json
from contextlib import closing
import tempfile
import unittest
from pathlib import Path

from app.inventory import Inventory


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "store.db"
        self.inventory = Inventory(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_reservation_and_delivery_are_idempotent(self) -> None:
        self.inventory.add("currency-100", "gift-code-1")
        self.assertTrue(self.inventory.ensure_order("fp-1", "currency-100", "buyer"))
        self.assertFalse(self.inventory.ensure_order("fp-1", "changed", "other"))

        first = self.inventory.reserve_for_order("fp-1", "currency-100")
        second = self.inventory.reserve_for_order("fp-1", "currency-100")
        self.assertIsNotNone(first)
        self.assertEqual(first, second)
        assert first is not None

        self.assertTrue(self.inventory.commit_delivery("fp-1", first.token))
        self.assertTrue(self.inventory.commit_delivery("fp-1", first.token))
        self.assertEqual(self.inventory.get_order("fp-1")["status"], "delivered")
        self.assertEqual(self.inventory.counts(), {})

    def test_failed_delivery_rolls_back_inventory(self) -> None:
        self.inventory.add("items", "gift-code-2")
        self.inventory.ensure_order("fp-2", "items", "buyer")
        reservation = self.inventory.reserve_for_order("fp-2", "items")
        self.assertIsNotNone(reservation)
        assert reservation is not None

        attempt_id = self.inventory.begin_delivery_attempt("fp-2")
        self.inventory.finish_delivery_attempt(attempt_id, "failed", "network timeout")
        self.inventory.rollback_reservation("fp-2", reservation.token, "network timeout")
        self.assertEqual(self.inventory.counts(), {"items": 1})
        self.assertEqual(self.inventory.get_order("fp-2")["status"], "failed")

        self.inventory.ensure_order("fp-3", "items", "buyer")
        next_reservation = self.inventory.reserve_for_order("fp-3", "items")
        self.assertIsNotNone(next_reservation)
        self.assertEqual(next_reservation.gift, "gift-code-2")

    def test_legacy_json_import_is_one_time(self) -> None:
        legacy = Path(self.temp_dir.name) / "inventory.json"
        legacy.write_text(json.dumps({"accounts": ["account-1", "account-2"]}), encoding="utf-8")
        self.assertEqual(self.inventory.import_legacy_json(legacy), 2)
        self.assertEqual(self.inventory.import_legacy_json(legacy), 0)
        self.assertEqual(self.inventory.counts(), {"accounts": 2})

    def test_schema_contains_catalog_migration(self) -> None:
        with closing(self.inventory.store._connect()) as connection:
            with connection:
                versions = [row[0] for row in connection.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            )]
        self.assertEqual(versions, [1, 2])


if __name__ == "__main__":
    unittest.main()
