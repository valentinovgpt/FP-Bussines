"""Container health check that does not expose or log credentials."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys


def main() -> int:
    data_dir = Path(os.getenv("DATA_DIR", "data"))
    inventory = data_dir / "inventory.json"
    if not data_dir.is_dir():
        print(f"data directory is missing: {data_dir}", file=sys.stderr)
        return 1
    for asset in ("index.html", "app.js", "styles.css"):
        if not Path(asset).is_file():
            print(f"web asset is missing: {asset}", file=sys.stderr)
            return 1
    if not inventory.exists():
        print(f"inventory file is missing: {inventory}", file=sys.stderr)
        return 1
    try:
        payload = json.loads(inventory.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"inventory is unreadable: {exc.__class__.__name__}", file=sys.stderr)
        return 1
    if not isinstance(payload, dict) or any(not isinstance(items, list) for items in payload.values()):
        print("inventory has an invalid shape", file=sys.stderr)
        return 1
    required = ("TELEGRAM_BOT_TOKEN", "FUNPAY_GOLDEN_KEY", "TELEGRAM_ADMIN_IDS")
    missing = [name for name in required if not os.getenv(name, "").strip()]
    if missing:
        print("missing runtime configuration: " + ", ".join(missing), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
