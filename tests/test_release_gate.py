import tempfile
import unittest
from pathlib import Path

from scripts.release_check import find_secret_failures


class ReleaseGateTests(unittest.TestCase):
    def test_templates_locales_and_runtime_env_are_not_false_positives(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env.example").write_text(
                "TELEGRAM_BOT_TOKEN=\nFUNPAY_GOLDEN_KEY=your-token-here\n",
                encoding="utf-8",
            )
            runtime_token = "123456789" + ":ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            (root / ".env").write_text(
                f"TELEGRAM_BOT_TOKEN={runtime_token}\n", encoding="utf-8"
            )
            (root / "locale.py").write_text(
                'MESSAGES = {"password": "Введите пароль и token для входа"}\n',
                encoding="utf-8",
            )
            # A local .env is runtime state, not a tracked release artifact.
            self.assertEqual(find_secret_failures(root), [])

    def test_real_token_shapes_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            # Build the fixture at runtime so this test source never contains a
            # credential-shaped literal that the scanner should flag.
            telegram_token = "123456789" + ":ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            (root / "leaked.txt").write_text(
                f"TELEGRAM_BOT_TOKEN={telegram_token}\n", encoding="utf-8"
            )
            self.assertEqual(find_secret_failures(root), ["leaked.txt"])

    def test_required_paths_include_cardinal_and_single_runtime_guard(self) -> None:
        from scripts.release_check import REQUIRED

        self.assertIn("funpay-cardinal/plugins/funpay_commerce_os.py", REQUIRED)
        self.assertIn("scripts/check_single_runtime.py", REQUIRED)


if __name__ == "__main__":
    unittest.main()
