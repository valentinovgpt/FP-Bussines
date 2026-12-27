"""Dependency-light release smoke tests.

These tests deliberately avoid importing the production service at collection
time because a release check must still be able to run before FunPay and
Telegram credentials or optional SDKs are installed.
"""

from __future__ import annotations

import ast
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class InventorySmokeTests(unittest.TestCase):
    def test_add_reserve_and_backup_are_durable(self) -> None:
        from app.inventory import Inventory

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inventory.json"
            inventory = Inventory(path)

            self.assertEqual(inventory.add("minecraft", "gift-1"), 1)
            self.assertEqual(inventory.add("minecraft", "gift-2"), 2)
            self.assertEqual(inventory.counts(), {"minecraft": 2})
            self.assertEqual(inventory.reserve_for_lot("Minecraft VIP"), ("minecraft", "gift-1"))
            self.assertEqual(inventory.counts(), {"minecraft": 1})
            self.assertIsNone(inventory.reserve_for_lot("unknown lot"))
            self.assertTrue(path.with_suffix(".bak").exists())

    def test_inventory_rejects_non_object_json(self) -> None:
        from app.inventory import Inventory

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inventory.json"
            path.write_text("[]", encoding="utf-8")
            with self.assertRaises(ValueError):
                Inventory(path).counts()


class StaticReleaseSmokeTests(unittest.TestCase):
    def test_python_sources_compile(self) -> None:
        source_files = list((ROOT / "app").glob("*.py")) + list((ROOT / "funpay-cardinal").glob("*.py"))
        self.assertGreater(len(source_files), 0)
        for path in source_files:
            with self.subTest(path=path):
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

    def test_frontend_script_parses_when_node_is_available(self) -> None:
        if shutil.which("node") is None:
            self.skipTest("Node.js is not installed")
        result = subprocess.run(
            ["node", "--check", "app.js"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_frontend_references_existing_assets(self) -> None:
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="styles.css"', html)
        self.assertIn('src="app.js"', html)
        self.assertTrue((ROOT / "styles.css").is_file())
        self.assertTrue((ROOT / "app.js").is_file())

    def test_env_example_declares_runtime_inputs(self) -> None:
        env = (ROOT / ".env.example").read_text(encoding="utf-8")
        for variable in ("TELEGRAM_BOT_TOKEN", "FUNPAY_GOLDEN_KEY", "TELEGRAM_ADMIN_IDS"):
            with self.subTest(variable=variable):
                self.assertIn(variable + "=", env)

    def test_order_notification_does_not_use_private_bot_state(self) -> None:
        """Guard against the current release blocker in process_order()."""
        source = (ROOT / "app" / "__main__.py").read_text(encoding="utf-8")
        self.assertNotIn("for admin_id in bot._admin_ids", source)
        self.assertIn("for admin_id in admin_ids", source)

    def test_seed_inventory_is_valid_json(self) -> None:
        inventory = json.loads((ROOT / "data" / "inventory.json").read_text(encoding="utf-8"))
        self.assertIsInstance(inventory, dict)


if __name__ == "__main__":
    unittest.main()
