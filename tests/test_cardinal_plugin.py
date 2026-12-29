import importlib.util
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).parents[1]
PLUGIN_PATH = ROOT / "funpay-cardinal" / "plugins" / "funpay_commerce_os.py"
RUNTIME_CHECK_PATH = ROOT / "scripts" / "check_single_runtime.py"


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class CardinalBridgeTests(unittest.TestCase):
    def test_metadata_and_handlers_are_dependency_free(self):
        module = load_module(PLUGIN_PATH, "funpay_commerce_os_metadata_test")
        self.assertEqual(module.NAME, "FunPay Commerce OS bridge")
        self.assertFalse(module.SETTINGS_PAGE)
        self.assertIsNone(module.BIND_TO_DELETE)
        self.assertIn(module.initialize_bridge, module.BIND_TO_POST_INIT)
        self.assertIn(module.record_delivery, module.BIND_TO_POST_DELIVERY)

    def test_records_native_delivery_in_release_sqlite_ledger_once(self):
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "store.db")
            audit_dir = str(Path(directory) / "fallback")
            os.environ["FCO_CARDINAL_DATA_DB"] = database
            os.environ["FCO_CARDINAL_DATA_DIR"] = audit_dir
            try:
                module = load_module(PLUGIN_PATH, "funpay_commerce_os_sqlite_test")
                order = SimpleNamespace(
                    id="order-1", buyer_username="buyer", description="Coins"
                )
                event = SimpleNamespace(
                    order=order, delivered=True, error=False, goods_delivered=2
                )
                module.initialize_bridge(object())
                module.record_delivery(object(), event)

                duplicate = SimpleNamespace(
                    order=order,
                    delivered=False,
                    error=True,
                    error_text="duplicate callback",
                    goods_delivered=0,
                )
                module.record_delivery(object(), duplicate)

                with sqlite3.connect(database) as connection:
                    status = connection.execute(
                        "SELECT status FROM orders WHERE id = ?", ("order-1",)
                    ).fetchone()
                    attempts = connection.execute(
                        "SELECT COUNT(*) FROM delivery_attempts WHERE order_id = ?",
                        ("order-1",),
                    ).fetchone()
                self.assertEqual(status[0], "delivered")
                self.assertEqual(attempts[0], 1)
                self.assertFalse(Path(audit_dir, "orders.json").exists())
            finally:
                os.environ.pop("FCO_CARDINAL_DATA_DB", None)
                os.environ.pop("FCO_CARDINAL_DATA_DIR", None)

    def test_runtime_check_rejects_duplicate_pollers(self):
        module = load_module(RUNTIME_CHECK_PATH, "single_runtime_check_test")
        self.assertEqual(
            module.find_conflicts(
                [
                    "python /srv/FunPayCardinal-main/main.py",
                    "python /srv/FunPayCardinal-main/main.py",
                ]
            ),
            ["found 2 Cardinal processes; keep exactly one"],
        )
        self.assertEqual(
            module.find_conflicts(
                ["python /srv/FunPayCardinal-main/main.py", "python -m app"]
            ),
            ["Cardinal and Commerce OS worker are both running; choose one runtime"],
        )
        self.assertEqual(module.find_conflicts(["python worker.py"]), [])


if __name__ == "__main__":
    unittest.main()
