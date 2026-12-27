import asyncio
import hashlib
import logging
from typing import Any

from aiogram import Bot

from .config import Settings
from .funpay_service import FunPayService
from .http_api import CommerceAPI
from .instance_lock import InstanceAlreadyRunning, InstanceLock
from .inventory import Inventory
from .order_ledger import OrderLedger
from .telegram_bot import build_dispatcher, run_bot

logger = logging.getLogger(__name__)


async def process_order(
    order: Any,
    funpay: FunPayService,
    inventory: Inventory,
    bot: Bot,
    admin_ids: frozenset[int],
    ledger: OrderLedger | None = None,
) -> None:
    description = str(getattr(order, "description", "") or "").strip()
    buyer = str(getattr(order, "buyer_username", "") or "").strip()
    order_id = _order_id(order, buyer, description)
    ledger = ledger or OrderLedger(inventory.path.with_name("orders.json"))
    claimed, existing = ledger.begin(order_id)
    if not claimed:
        logger.info("Skipping duplicate FunPay order %s (status=%s)", order_id, existing and existing.get("status"))
        return

    if not buyer:
        ledger.update(order_id, "failed", error="Покупатель не указан", description=description)
        await _notify_admins(bot, admin_ids, f"Не удалось выдать заказ {order_id}: покупатель не указан")
        return

    quantity = getattr(order, "amount", 1) or 1
    try:
        quantity = max(1, int(quantity))
    except (TypeError, ValueError):
        quantity = 1

    reserved = inventory.reserve_many_for_lot(description, quantity)
    if reserved is None:
        try:
            funpay.send_to_buyer(
                buyer,
                "Заказ получен, но подходящий товар временно закончился. "
                "Продавец уже получил уведомление.",
                chat_id=getattr(order, "chat_id", None),
            )
        except Exception as error:
            logger.exception("Could not notify buyer about missing stock for %s", order_id)
            ledger.update(order_id, "failed", error=str(error), buyer=buyer, description=description)
            await _notify_admins(bot, admin_ids, f"Нет товара и не удалось уведомить покупателя по заказу {order_id}: {error}")
            return
        ledger.update(order_id, "out_of_stock", buyer=buyer, description=description)
        await _notify_admins(bot, admin_ids, f"Нет товара для заказа {order_id}. Лот: {description}")
        return

    lot_key, gifts = reserved
    ledger.update(
        order_id,
        "processing",
        buyer=buyer,
        description=description,
        lot_key=lot_key,
        gifts=gifts,
        quantity=quantity,
    )
    try:
        delivery = "\n".join(gifts)
        funpay.send_to_buyer(
            buyer,
            f"Спасибо за заказ!\n\nТвой товар:\n{delivery}",
            chat_id=getattr(order, "chat_id", None),
        )
    except Exception as error:
        logger.exception("Delivery failed for FunPay order %s", order_id)
        inventory.release_many(lot_key, gifts)
        ledger.update(order_id, "failed", error=str(error))
        await _notify_admins(bot, admin_ids, f"Ошибка выдачи заказа {order_id}: {error}")
        return

    ledger.update(order_id, "delivered")
    await _notify_admins(bot, admin_ids, f"Заказ {order_id} выдан покупателю {buyer}. Лот: {lot_key}")


def _order_id(order: Any, buyer: str, description: str) -> str:
    value = getattr(order, "id", None)
    if value is not None and str(value).strip():
        return str(value).strip()
    raw = "|".join((buyer, description, str(getattr(order, "chat_id", ""))))
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]
    return f"unknown-{digest}"


async def _notify_admins(bot: Bot, admin_ids: frozenset[int], text: str) -> None:
    results = await asyncio.gather(
        *(bot.send_message(chat_id=admin_id, text=text) for admin_id in admin_ids),
        return_exceptions=True,
    )
    for result in results:
        if isinstance(result, Exception):
            logger.warning("Не удалось отправить уведомление администратору: %s", result)


async def main() -> None:
    settings = Settings.from_environment()
    settings.validate_for_run()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(message)s")
    lock = InstanceLock(settings.data_dir / ".funpay-commerce-os.lock")
    try:
        lock.acquire()
    except InstanceAlreadyRunning as error:
        logger.error("%s", error)
        return

    try:
        inventory = Inventory(settings.data_dir / "inventory.json")
        ledger = OrderLedger(
            settings.data_dir / "orders.json",
            processing_lease_seconds=settings.order_processing_lease_seconds,
        )
        funpay = FunPayService(
            settings.funpay_golden_key,
            settings.funpay_user_agent,
            settings.funpay_poll_seconds,
        )
        bot = Bot(settings.telegram_bot_token)
        dispatcher = build_dispatcher(inventory, settings.telegram_admin_ids)
        api = CommerceAPI(settings.web_host, settings.web_port)
        api.start()

        async def handle_order(order) -> None:
            await process_order(
                order, funpay, inventory, bot, settings.telegram_admin_ids, ledger
            )

        try:
            await asyncio.gather(
                funpay.listen(handle_order),
                run_bot(bot, dispatcher),
            )
        finally:
            api.close()
    finally:
        lock.release()


if __name__ == "__main__":
    asyncio.run(main())
