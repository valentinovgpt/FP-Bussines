import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace


PLUGIN_PATH = Path(__file__).parents[1] / "funpay-cardinal" / "plugins" / "funpay_commerce_os.py"
RUNTIME_CHECK_PATH = Path(__file__).parents[1] / "scripts" / "check_single_runtime.py"


def load_plugin():
    spec = importlib.util.spec_from_file_location("funpay_commerce_os_test", PLUGIN_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def load_runtime_check():
    spec = importlib.util.spec_from_file_location("single_runtime_check_test", RUNTIME_CHECK_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class CardinalBridgeTests(unittest.TestCase):
    def test_metadata_and_handlers_are_dependency_free(self):
        module = load_plugin()
        self.assertEqual(module.NAME, "FunPay Commerce OS bridge")
        self.assertFalse(module.SETTINGS_PAGE)
        self.assertIsNone(module.BIND_TO_DELETE)
        self.assertIn(module.initialize_bridge, module.BIND_TO_POST_INIT)
        self.assertIn(module.record_delivery, module.BIND_TO_POST_DELIVERY)

    def test_records_native_cardinal_delivery_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            os.environ["FCO_CARDINAL_DATA_DIR"] = directory
            try:
                module = load_plugin()
                module._DATA_DIR = Path(directory)
                module._LEDGER_PATH = Path(directory) / "orders.json"
                order = SimpleNamespace(id="order-1", buyer_username="buyer", description="Coins")
                event = SimpleNamespace(order=order, delivered=True, error=False, goods_delivered=2)
                module.initialize_bridge(object())
                module.record_delivery(object(), event)
                duplicate = SimpleNamespace(order=order, delivered=False, error=False, goods_delivered=0)
                module.record_delivery(object(), duplicate)
                payload = module._LEDGER_PATH.read_text(encoding="utf-8")
                self.assertIn('"status": "delivered"', payload)
                self.assertIn('"goods_delivered": 2', payload)
            finally:
                os.environ.pop("FCO_CARDINAL_DATA_DIR", None)

    def test_runtime_check_rejects_duplicate_pollers(self):
        module = load_runtime_check()
        self.assertEqual(
            module.find_conflicts([
                "python /srv/FunPayCardinal-main/main.py",
                "python /srv/FunPayCardinal-main/main.py",
            ]),
            ["found 2 Cardinal processes; keep exactly one"],
        )
        self.assertEqual(
            module.find_conflicts(["python /srv/FunPayCardinal-main/main.py", "python -m app"],
            ),
            ["Cardinal and Commerce OS worker are both running; choose one runtime"],
        )
        self.assertEqual(module.find_conflicts(["python main.py", "python worker.py"]), [])


if __name__ == "__main__":
    unittest.main()
