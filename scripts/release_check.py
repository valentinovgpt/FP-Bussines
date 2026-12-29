"""Static release gate for the portable FunPay Commerce OS checkout.

The gate scans only tracked files and never reads local .env/runtime data.
It catches real Telegram token-shaped leaks while allowing blank templates.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKEN_RE = re.compile(r"\b\d{8,14}:[A-Za-z0-9_-]{30,}\b")
REQUIRED = (
    ".env.example",
    "Dockerfile",
    "app/__main__.py",
    "app/storage.py",
    "app/cardinal_adapter.py",
    "funpay-cardinal/plugins/funpay_commerce_os.py",
    "scripts/check_single_runtime.py",
    "scripts/backup_restore.py",
    "tests/test_cardinal_plugin.py",
    "tests/test_backup_restore.py",
)


def tracked_files() -> list[Path]:
    try:
        result = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return []
    return [ROOT / item for item in result.stdout.decode().split("\0") if item]


def main() -> int:
    failures: list[str] = []
    for relative in REQUIRED:
        if not (ROOT / relative).is_file():
            failures.append(f"missing required release file: {relative}")

    for path in tracked_files():
        if path.suffix.lower() not in {".py", ".js", ".mjs", ".json", ".yml", ".yaml", ".md", ".cfg", ".env"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if TOKEN_RE.search(text):
            failures.append(f"possible Telegram token in tracked file: {path.relative_to(ROOT)}")

    docs = []
    for relative in ("README.md", "funpay-cardinal/INTEGRATION.md", "docs/RELEASE_RUNBOOK.md"):
        path = ROOT / relative
        if path.is_file():
            docs.append(path.read_text(encoding="utf-8").lower())
    joined = "\n".join(docs)
    if "cardinal" not in joined:
        failures.append("release docs do not describe Cardinal runtime")
    if not any(phrase in joined for phrase in ("one runtime", "only one", "один runtime", "один экземпляр", "единственный runtime")):
        failures.append("release docs do not describe the one-runtime rule")
    if "backup" not in joined or "restore" not in joined:
        failures.append("release docs do not describe backup and restore")

    if failures:
        print("Release checks failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print("Release checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
