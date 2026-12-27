"""FunPay Commerce OS bridge for FunPay Cardinal.

This plugin deliberately uses Cardinal's existing paid-order/auto-delivery
pipeline. It does not start another FunPay runner or Telegram polling loop.
Install it in Cardinal's `plugins/` directory and keep Cardinal's native
`autoDelivery=1` enabled.

The bridge records the result of Cardinal's delivery event in a small private
ledger. This gives the storefront/operations tooling an auditable source
without duplicating delivery or handling credentials.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

NAME = "FunPay Commerce OS bridge"
VERSION = "1.0.0"
DESCRIPTION = "Records Cardinal auto-delivery results for the Commerce OS."
CREDITS = "FunPay Commerce OS"
SETTINGS_PAGE = False
UUID = "5a3f6482-52e6-4d7b-bf77-7a8a2e8de0e0"
BIND_TO_DELETE = None

logger = logging.getLogger("FCO.CardinalBridge")
_LOCK = threading.RLock()
_DATA_DIR = Path(os.environ.get("FCO_CARDINAL_DATA_DIR", "storage/fco_bridge"))
_LEDGER_PATH = _DATA_DIR / "orders.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_ledger() -> dict[str, dict[str, Any]] | None:
    if not _LEDGER_PATH.exists():
        return {}
    try:
        payload = json.loads(_LEDGER_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        logger.error("FCO bridge ledger is unreadable; refusing to overwrite it: %s", error)
        return None
    if not isinstance(payload, dict) or not all(isinstance(k, str) and isinstance(v, dict) for k, v in payload.items()):
        logger.error("FCO bridge ledger has an invalid shape; refusing to overwrite it")
        return None
    return payload


def _write_ledger(payload: dict[str, dict[str, Any]]) -> None:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix="orders.", suffix=".tmp", dir=_DATA_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, _LEDGER_PATH)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def initialize_bridge(cardinal: Any) -> None:
    """Create the private state directory without touching Cardinal runtime."""
    del cardinal
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not _LEDGER_PATH.exists():
        _write_ledger({})
    logger.info("Commerce OS Cardinal bridge enabled; ledger=%s", _LEDGER_PATH)


def record_delivery(cardinal: Any, event: Any) -> None:
    """Record Cardinal's already-completed delivery result exactly once."""
    del cardinal
    order = getattr(event, "order", None)
    order_id = str(getattr(order, "id", "") or "").strip()
    if not order_id:
        logger.warning("Skipping Cardinal delivery event without an order id")
        return

    delivered = bool(getattr(event, "delivered", False))
    failed = bool(getattr(event, "error", False))
    status = "delivered" if delivered else ("failed" if failed else "skipped")
    record: dict[str, Any] = {
        "status": status,
        "buyer": str(getattr(order, "buyer_username", "") or ""),
        "lot": str(getattr(order, "description", "") or ""),
        "goods_delivered": int(getattr(event, "goods_delivered", 0) or 0),
        "updated_at": _now(),
    }

    with _LOCK:
        ledger = _read_ledger()
        if ledger is None:
            return
        previous = ledger.get(order_id)
        # A later duplicate/skipped event must not erase a successful delivery.
        if previous and previous.get("status") == "delivered" and status != "delivered":
            return
        ledger[order_id] = record
        try:
            _write_ledger(ledger)
        except OSError:
            logger.exception("Could not persist Cardinal delivery %s", order_id)


BIND_TO_POST_INIT = [initialize_bridge]
BIND_TO_POST_DELIVERY = [record_delivery]
