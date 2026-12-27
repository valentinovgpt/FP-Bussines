"""Configuration and filesystem readiness check for the root worker.

This check deliberately does not call Telegram or FunPay. It only verifies that
non-secret API configuration is valid and the worker's data directory is usable.
External connectivity belongs in a separate smoke test with safe test
credentials and must not be part of a container healthcheck.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from app.config import Settings


def _error(message: str) -> int:
    print(f"NOT READY: {message}", file=sys.stderr)
    return 1


def check_readiness() -> int:
    try:
        settings = Settings.from_environment()
        settings.validate_for_api()
    except Exception as exc:  # configuration errors must become a stable exit code
        return _error(str(exc))

    data_dir = Path(settings.data_dir)
    if not data_dir.exists():
        return _error(f"DATA_DIR does not exist: {data_dir}")
    if not data_dir.is_dir():
        return _error(f"DATA_DIR is not a directory: {data_dir}")

    probe = data_dir / ".readiness-probe"
    try:
        probe.write_text("ok\n", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        return _error(f"DATA_DIR is not writable: {exc}")

    print("READY")
    return 0


def main() -> None:
    raise SystemExit(check_readiness())


if __name__ == "__main__":
    main()
