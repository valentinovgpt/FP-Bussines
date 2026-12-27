from pathlib import Path

from .storage import Reservation, SQLiteStore


class Inventory:
    def __init__(self, path: Path) -> None:
        self.store = SQLiteStore(path)

    def counts(self) -> dict[str, int]:
        return self.store.counts()

    def add(self, lot_key: str, gift: str) -> int:
        return self.store.add_inventory(lot_key, gift)

    def ensure_order(self, order_id: str, description: str, buyer_username: str) -> bool:
        return self.store.ensure_order(order_id, description, buyer_username)

    def get_order(self, order_id: str) -> dict[str, object] | None:
        return self.store.get_order(order_id)

    def reserve_for_order(self, order_id: str, lot_description: str) -> Reservation | None:
        return self.store.reserve_for_order(order_id, lot_description)

    def begin_delivery_attempt(self, order_id: str) -> int:
        return self.store.begin_delivery_attempt(order_id)

    def finish_delivery_attempt(self, attempt_id: int, status: str, error: str | None = None) -> None:
        self.store.finish_delivery_attempt(attempt_id, status, error)

    def commit_delivery(self, order_id: str, token: str) -> bool:
        return self.store.commit_delivery(order_id, token)

    def record_external_delivery(
        self,
        order_id: str,
        *,
        success: bool,
        error: str | None = None,
        source: str = "external",
    ) -> bool:
        return self.store.record_external_delivery(
            order_id, success=success, error=error, source=source
        )

    def rollback_reservation(self, order_id: str, token: str, error: str) -> None:
        self.store.rollback_reservation(order_id, token, error)

    def import_legacy_json(self, path: Path) -> int:
        return self.store.import_legacy_json(path)

    def reserve_for_lot(self, lot_description: str) -> tuple[str, str] | None:
        # Compatibility helper for old callers. New order processing must use
        # reserve_for_order so reservation and delivery are tied to an order ID.
        import uuid

        order_id = f"legacy-{uuid.uuid4().hex}"
        self.ensure_order(order_id, lot_description, "")
        reservation = self.reserve_for_order(order_id, lot_description)
        if reservation is None:
            return None
        self.commit_delivery(order_id, reservation.token)
        return reservation.lot_key, reservation.gift

