import tempfile
import unittest
from pathlib import Path

from scripts.release_check import find_secret_failures


class ReleaseGateTests(unittest.TestCase):
    def test_secret_scanner_accepts_templates_and_rejects_token_shapes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env.example").write_text(
                "TELEGRAM_BOT_TOKEN=\nFUNPAY_GOLDEN_KEY=\n", encoding="utf-8"
            )
            self.assertEqual(find_secret_failures(root), [])

            (root / "leaked.txt").write_text(
                "TELEGRAM_BOT_TOKEN=123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ\n",
                encoding="utf-8",
            )
            self.assertEqual(find_secret_failures(root), ["leaked.txt"])

    def test_required_paths_include_cardinal_and_single_runtime_guard(self) -> None:
        from scripts.release_check import REQUIRED

        self.assertIn("funpay-cardinal/plugins/funpay_commerce_os.py", REQUIRED)
        self.assertIn("scripts/check_single_runtime.py", REQUIRED)


if __name__ == "__main__":
    unittest.main()
