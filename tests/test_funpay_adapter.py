import importlib.util
import os
import tempfile
import unittest
from pathlib import Path


PLUGIN_PATH = Path(__file__).parents[1] / "funpay-cardinal" / "plugins" / "funpay_commerce_os.py"


def load_plugin():
    spec = importlib.util.spec_from_file_location("funpay_commerce_os_test", PLUGIN_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module._store_cache.clear()
    return module


class Order:
    def __init__(self, order_id: str, description: str = "currency-100", buyer: str = "buyer"):
        self.id = order_id
        self.description = description
        self.buyer_username = buyer


NewOrderEvent = type("NewOrderEvent", (object,), {})


class FunPayAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "store.db"
        os.environ["FCO_SQLITE_PATH"] = str(self.database)
        self.plugin = load_plugin()

    def tearDown(self) -> None:
        os.environ.pop("FCO_SQLITE_PATH", None)
        self.temp_dir.cleanup()

    def event(self, order_id: str) -> object:
        event = NewOrderEvent()
        event.order = Order(order_id)
        event.delivered = False
        event.error = 0
        event.error_text = None
        return event

    def test_verified_new_order_is_recorded_without_consuming_sqlite_inventory(self) -> None:
        event = self.event("fp-cardinal-1")
        self.plugin.register_new_order(None, event)
        self.plugin.register_new_order(None, event)

        store = self.plugin._store()
        self.assertEqual(store.get_order("fp-cardinal-1")["status"], "received")
        self.assertEqual(store.counts(), {})

    def test_native_cardinal_delivery_is_committed_once(self) -> None:
        store = self.plugin._store()
        store.add_inventory("currency-100", "unused-shared-item")
        event = self.event("fp-cardinal-2")
        event.delivered = True

        self.plugin.register_new_order(None, event)
        self.plugin.record_post_delivery(None, event)

        order = store.get_order("fp-cardinal-2")
        self.assertEqual(order["status"], "delivered")
        self.assertEqual(order["attempt_count"], 1)
        self.assertEqual(store.counts(), {"currency-100": 1})

    def test_failed_native_delivery_is_recorded_for_reconciliation(self) -> None:
        event = self.event("fp-cardinal-3")
        event.error = 1
        event.error_text = "Cardinal could not send the product"

        self.plugin.register_new_order(None, event)

        order = self.plugin._store().get_order("fp-cardinal-3")
        self.assertEqual(order["status"], "failed")
        self.assertIn("could not send", order["last_error"])

    def test_non_new_order_event_is_ignored(self) -> None:
        self.plugin.register_new_order(None, object())
        self.assertFalse(self.database.exists())

    def test_new_order_class_with_wrong_event_type_is_ignored(self) -> None:
        event = self.event("fp-wrong-type")
        event.type = type("EventType", (), {"name": "ORDER_STATUS_CHANGED"})()
        self.plugin.register_new_order(None, event)
        self.assertFalse(self.database.exists())


if __name__ == "__main__":
    unittest.main()
