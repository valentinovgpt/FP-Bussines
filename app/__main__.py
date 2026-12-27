import asyncio
import logging

from aiogram import Bot

from .config import Settings
from .funpay_service import FunPayService
from .inventory import Inventory
from .rates import RateBook
from .telegram_bot import build_dispatcher, run_bot


async def process_order(
    order,
    funpay: FunPayService,
    inventory: Inventory,
    bot: Bot,
    admin_ids: frozenset[int],
) -> None:
    description = str(getattr(order, "description", ""))
    buyer = str(getattr(order, "buyer_username", ""))
    order_id = str(getattr(order, "id", "unknown"))
    reserved = inventory.reserve_for_lot(description)
    if reserved is None:
        funpay.send_to_buyer(
            buyer,
            "����� ����祭, �� ���室�騩 ⮢�� �६���� �����稫��. "
            "�த���� 㦥 ����稫 㢥��������.",
        )
        for admin_id in admin_ids:
            await bot.send_message(
                chat_id=admin_id,
                text=f"��� ⮢�� ��� ������ {order_id}. ���: {description}",
            )
        return
    lot_key, gift = reserved
    funpay.send_to_buyer(buyer, f"���ᨡ� �� �����!\n\n���� ⮢��:\n{gift}")
    for admin_id in admin_ids:
        await bot.send_message(
            chat_id=admin_id,
            text=f"����� {order_id} �뤠� ���㯠⥫� {buyer}. ���: {lot_key}",
        )


async def main() -> None:
    settings = Settings.from_environment()
    settings.validate_for_run()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(message)s")

    inventory = Inventory(settings.data_dir / "inventory.json")
    rates = RateBook(settings.data_dir / "rates.json")
    funpay = FunPayService(
        settings.funpay_golden_key,
        settings.funpay_user_agent,
        settings.funpay_poll_seconds,
    )
    bot = Bot(settings.telegram_bot_token)
    dispatcher = build_dispatcher(inventory, settings.telegram_admin_ids, rates)

    async def handle_order(order) -> None:
        await process_order(order, funpay, inventory, bot, settings.telegram_admin_ids)

    await asyncio.gather(
        funpay.listen(handle_order),
        run_bot(bot, dispatcher),
    )


if __name__ == "__main__":
    asyncio.run(main())

