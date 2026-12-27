"""Safe bridge for a verified FunPay Cardinal delivery.

Cardinal remains the only component that receives the external FunPay event and
sends the buyer's item. This module only records the verified result in the
shared SQLite ledger; it never sends Telegram/FunPay messages or reserves a
second item.
"""

from __future__ import annotations

from dataclasses import dataclass

from .storage import SQLiteStore


@dataclass(frozen=True)
class CardinalDeliveryResult:
    """Outcome returned to a Cardinal plugin after ledger recording."""

    order_id: str
    recorded: bool
    status: str


def record_cardinal_delivery(
    store: SQLiteStore,
    *,
    order_id: str,
    description: str,
    buyer_username: str,
    success: bool,
    error: str | None = None,
) -> CardinalDeliveryResult:
    """Record one verified Cardinal delivery result.

    The caller must invoke this only from Cardinal's verified paid-order and
    штатной автовыдачи path. A browser/API request is not an allowed caller.
    record_external_delivery makes repeated callbacks for an already delivered
    order a no-op, while failed callbacks remain retryable.
    """

    normalized_id = str(order_id).strip()
    if not normalized_id:
        raise ValueError("order_id не может быть пустым")
    normalized_description = str(description).strip()
    normalized_buyer = str(buyer_username).strip()
    if not normalized_description:
        raise ValueError("description не может быть пустым")
    if not normalized_buyer:
        raise ValueError("buyer_username не может быть пустым")

    store.ensure_order(normalized_id, normalized_description, normalized_buyer)
    recorded = store.record_external_delivery(
        normalized_id,
        success=bool(success),
        error=error,
        source="funpay-cardinal",
    )
    order = store.get_order(normalized_id)
    if order is None:
        raise RuntimeError("Заказ исчез из SQLite после записи Cardinal delivery")
    return CardinalDeliveryResult(
        order_id=normalized_id,
        recorded=recorded,
        status=str(order["status"]),
    )
