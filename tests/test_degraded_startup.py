import json
import os
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from app.config import (
    DependencyStatus,
    Settings,
    _load_dotenv_fallback,
    select_worker_mode,
)
from app.http_api import make_server
from app.inventory import Inventory


def _settings(**overrides):
    values = dict(
        telegram_bot_token="telegram-token",
        funpay_golden_key="funpay-key",
        funpay_user_agent="Mozilla/5.0",
        telegram_admin_ids=frozenset({1}),
        data_dir=Path("data"),
        log_level="INFO",
        funpay_poll_seconds=5,
        delivery_retries=3,
        delivery_retry_base_seconds=1.0,
        api_host="127.0.0.1",
        api_port=8080,
        admin_api_token="",
    )
    values.update(overrides)
    return Settings(**values)


class DegradedStartupTests(unittest.TestCase):
    def test_fallback_env_parser_does_not_override_process_environment(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text("FCO_TEST_FALLBACK=from-file\nFCO_TEST_QUOTED='quoted'\n", encoding="utf-8")
            os.environ["FCO_TEST_FALLBACK"] = "from-process"
            try:
                _load_dotenv_fallback(path)
                self.assertEqual(os.environ["FCO_TEST_FALLBACK"], "from-process")
                self.assertEqual(os.environ["FCO_TEST_QUOTED"], "quoted")
            finally:
                os.environ.pop("FCO_TEST_FALLBACK", None)
                os.environ.pop("FCO_TEST_QUOTED", None)

    def test_missing_dependency_selects_degraded_mode(self) -> None:
        status = DependencyStatus(False, ("aiogram", "FunPayAPI"))
        self.assertEqual(select_worker_mode(_settings(), status), "degraded")

    def test_missing_worker_configuration_selects_degraded_mode(self) -> None:
        status = DependencyStatus(True, ())
        self.assertEqual(select_worker_mode(_settings(telegram_bot_token=""), status), "degraded")

    def test_full_mode_requires_dependencies_and_configuration(self) -> None:
        self.assertEqual(select_worker_mode(_settings(), DependencyStatus(True, ())), "full")

    def test_health_reports_worker_offline_reason(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            inventory = Inventory(Path(directory) / "store.db")
            health_state = {
                "status": "degraded",
                "worker_online": False,
                "worker_offline": True,
                "worker_reason": "missing Python packages: aiogram",
            }
            server = make_server("127.0.0.1", 0, inventory.store, "", health_state=health_state)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{server.server_port}/health", timeout=3
                ) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                self.assertEqual(payload["status"], "degraded")
                self.assertTrue(payload["worker_offline"])
                self.assertFalse(payload["worker_online"])
                self.assertIn("aiogram", payload["worker_reason"])
                self.assertEqual(payload["payments"], "not_configured")
            finally:
                server.shutdown()
                thread.join(timeout=3)
                server.server_close()

    def test_worker_modules_import_without_external_packages(self) -> None:
        # Imports must stay lazy so a minimal install can still serve the API.
        import app.__main__  # noqa: F401
        import app.funpay_service  # noqa: F401
        import app.telegram_bot  # noqa: F401


if __name__ == "__main__":
    unittest.main()
