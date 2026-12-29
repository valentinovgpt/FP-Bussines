"""FunPay Commerce OS bridge for FunPay Cardinal.

Cardinal remains the only FunPay and Telegram polling runtime. The plugin
consumes Cardinal's post-delivery callback and records the result in the
release-candidate SQLite ledger when app.storage is available. If Cardinal is
installed separately without this repository on PYTHONPATH, it falls back to a
private JSON audit ledger and never starts another worker.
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

try:
    from app.storage import SQLiteStore
except (ImportError, ModuleNotFoundError):
    SQLiteStore = None  # type: ignore[assignment,misc]

NAME = "FunPay Commerce OS bridge"
VERSION = "1.1.0"
DESCRIPTION = "Records Cardinal auto-delivery results in the Commerce OS ledger."
CREDITS = "FunPay Commerce OS"
SETTINGS_PAGE = False
UUID = "5a3f6482-52e6-4d7b-bf77-7a8a2e8de0e0"
BIND_TO_DELETE = None

logger = logging.getLogger("FCO.CardinalBridge")
_LOCK = threading.RLock()
_DATA_DB = Path(os.environ.get("FCO_CARDINAL_DATA_DB", "data/store.db"))
_FALLBACK_DIR = Path(os.environ.get("FCO_CARDINAL_DATA_DIR", "storage/fco_bridge"))
_FALLBACK_LEDGER = _FALLBACK_DIR / "orders.json"
_STORE: Any | None = None
_STORE_UNAVAILABLE = False


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_store() -> Any | None:
    global _STORE, _STORE_UNAVAILABLE
    if _STORE is not None or _STORE_UNAVAILABLE:
        return _STORE
    if SQLiteStore is None:
        _STORE_UNAVAILABLE = True
        return None
    try:
        _STORE = SQLiteStore(_DATA_DB)
    except Exception:
        logger.exception("Commerce OS SQLite ledger is unavailable; using private audit fallback")
        _STORE_UNAVAILABLE = True
    return _STORE


def _read_fallback() -> dict[str, dict[str, Any]] | None:
    if not _FALLBACK_LEDGER.exists():
        return {}
    try:
        payload = json.loads(_FALLBACK_LEDGER.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        logger.error("FCO fallback ledger is unreadable; refusing to overwrite it: %s", error)
        return None
    if not isinstance(payload, dict) or not all(isinstance(k, str) and isinstance(v, dict) for k, v in payload.items()):
        logger.error("FCO fallback ledger has an invalid shape; refusing to overwrite it")
        return None
    return payload


def _write_fallback(payload: dict[str, dict[str, Any]]) -> None:
    _FALLBACK_DIR.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix="orders.", suffix=".tmp", dir=_FALLBACK_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, _FALLBACK_LEDGER)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def initialize_bridge(cardinal: Any) -> None:
    """Initialize only the ledger; never start polling or a second bot."""
    auto_delivery = getattr(cardinal, "autodelivery_enabled", None)
    if auto_delivery is False:
        logger.warning(
            "Commerce OS bridge loaded while Cardinal autoDelivery is disabled; "
            "no native deliveries will reach this bridge"
        )
    with _LOCK:
        if _get_store() is not None:
            logger.info("Commerce OS Cardinal bridge enabled; SQLite ledger=%s", _DATA_DB)
            return
        _FALLBACK_DIR.mkdir(parents=True, exist_ok=True)
        if not _FALLBACK_LEDGER.exists():
            _write_fallback({})
        logger.info("Commerce OS Cardinal bridge enabled; audit ledger=%s", _FALLBACK_LEDGER)


def _record_fallback(order: Any, event: Any, status: str, error: str | None) -> None:
    order_id = str(getattr(order, "id", "") or "").strip()
    with _LOCK:
        ledger = _read_fallback()
        if ledger is None:
            return
        previous = ledger.get(order_id)
        if previous and previous.get("status") == "delivered" and status != "delivered":
            return
        ledger[order_id] = {
            "status": status,
            "buyer": str(getattr(order, "buyer_username", "") or ""),
            "lot": str(getattr(order, "description", "") or ""),
            "goods_delivered": int(getattr(event, "goods_delivered", 0) or 0),
            "error": error,
            "updated_at": _now(),
        }
        try:
            _write_fallback(ledger)
        except OSError:
            logger.exception("Could not persist Cardinal fallback delivery %s", order_id)


def record_delivery(cardinal: Any, event: Any) -> None:
    """Record Cardinal's already-completed delivery exactly once."""
    del cardinal
    order = getattr(event, "order", None)
    order_id = str(getattr(order, "id", "") or "").strip()
    if not order_id:
        logger.warning("Skipping Cardinal delivery event without an order id")
        return

    delivered = bool(getattr(event, "delivered", False))
    failed = bool(getattr(event, "error", False))
    if not delivered and not failed:
        logger.info("Skipping non-terminal Cardinal delivery event %s", order_id)
        return
    error = str(getattr(event, "error_text", "") or "Cardinal delivery failed") if failed else None
    description = str(getattr(order, "description", "") or "")
    buyer = str(getattr(order, "buyer_username", "") or "")

    store = _get_store()
    if store is not None:
        try:
            store.ensure_order(order_id, description, buyer)
            store.record_external_delivery(
                order_id, success=delivered, error=error, source="cardinal"
            )
        except Exception:
            logger.exception("Could not persist Cardinal delivery %s in SQLite", order_id)
        return

    _record_fallback(order, event, "delivered" if delivered else "failed", error)


BIND_TO_POST_INIT = [initialize_bridge]
BIND_TO_POST_DELIVERY = [record_delivery]
