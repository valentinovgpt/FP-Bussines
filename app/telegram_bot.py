import logging

from aiogram import Bot, Dispatcher, Router
from aiogram.filters import Command
from aiogram.types import Message

from .inventory import Inventory


logger = logging.getLogger(__name__)


def build_dispatcher(inventory: Inventory, admin_ids: frozenset[int]) -> Dispatcher:
    router = Router()

    def is_admin(message: Message) -> bool:
        return bool(message.from_user and message.from_user.id in admin_ids)

    @router.message(Command("status"))
    async def status(message: Message) -> None:
        if is_admin(message):
            await message.answer("FunPay Commerce OS запущен. Уведомления активны.")

    @router.message(Command("inventory"))
    async def inventory_status(message: Message) -> None:
        if not is_admin(message):
            return
        counts = inventory.counts()
        if not counts:
            await message.answer("Запас пуст.")
            return
        await message.answer("\n".join(f"{key}: {count}" for key, count in counts.items()))

    @router.message(Command("add"))
    async def add_inventory(message: Message) -> None:
        if not is_admin(message):
            return
        parts = (message.text or "").split(maxsplit=2)
        if len(parts) != 3:
            await message.answer("Формат: /add <ключ-лота> <подарок>")
            return
        count = inventory.add(parts[1], parts[2])
        await message.answer(f"Позиция добавлена. Остаток для {parts[1]}: {count}")

    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    return dispatcher


async def run_bot(bot: Bot, dispatcher: Dispatcher) -> None:
    try:
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()

