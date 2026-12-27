import logging
from decimal import Decimal, InvalidOperation

from aiogram import Bot, Dispatcher, Router
from aiogram.filters import Command
from aiogram.types import Message

from .inventory import Inventory
from .rates import RateBook


logger = logging.getLogger(__name__)


def _is_admin(message: Message, admin_ids: frozenset[int]) -> bool:
    return bool(message.from_user and message.from_user.id in admin_ids)


def _decimal_arg(value: str) -> Decimal:
    normalized = value.replace(" ", "").replace(",", ".")
    try:
        return Decimal(normalized)
    except InvalidOperation as exc:
        raise ValueError("���祭�� ������ ���� �᫮�") from exc


def _money(value: Decimal) -> str:
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


def build_dispatcher(
    inventory: Inventory,
    admin_ids: frozenset[int],
    rates: RateBook | None = None,
) -> Dispatcher:
    router = Router()
    rate_book = rates

    @router.message(Command("status"))
    async def status(message: Message) -> None:
        if _is_admin(message, admin_ids):
            await message.answer("FunPay Commerce OS ����饭. ����������� ��⨢��.")

    @router.message(Command("inventory"))
    async def inventory_status(message: Message) -> None:
        if not _is_admin(message, admin_ids):
            return
        counts = inventory.counts()
        if not counts:
            await message.answer("����� ����.")
            return
        await message.answer("\n".join(f"{key}: {count}" for key, count in counts.items()))

    @router.message(Command("add"))
    async def add_inventory(message: Message) -> None:
        if not _is_admin(message, admin_ids):
            return
        parts = (message.text or "").split(maxsplit=2)
        if len(parts) != 3:
            await message.answer("��ଠ�: /add <����-���> <����ப>")
            return
        count = inventory.add(parts[1], parts[2])
        await message.answer(f"������ ���������. ���⮪ ��� {parts[1]}: {count}")

    @router.message(Command("calc"))
    async def calculate(message: Message) -> None:
        if rate_book is None:
            await message.answer("�������� ���� ��� �� ��������.")
            return
        parts = (message.text or "").split()
        if len(parts) not in {2, 3}:
            await message.answer("��ଠ�: /calc <�㬬�> [����]")
            return
        try:
            amount = _decimal_arg(parts[1])
            volume = _decimal_arg(parts[2]) if len(parts) == 3 else None
            result = rate_book.calculate(amount, volume)
        except (ValueError, KeyError) as exc:
            await message.answer(f"�訡�� �����: {exc}")
            return
        await message.answer(
            "������\n"
            f"�㬬�: {_money(result.amount)} RUB\n"
            f"��������: {result.range_label} RUB\n"
            f"����: {_money(result.course)}\n"
            f"�⮣�: {_money(result.total)}\n"
            f"��᫥���� ����ன��: ०�� {result.mode}"
        )

    @router.message(Command("rates"))
    async def rates(message: Message) -> None:
        if rate_book is None:
            await message.answer("�������� ���� ��� �� ��������.")
            return
        lines = [f"�����: {rate_book.mode}", f"����: {_money(rate_book.base_value)}"]
        for item in rate_book.ranges.values():
            maximum = "?" if item.maximum is None else f"{item.maximum:,}".replace(",", " ")
            manual = "-" if item.manual_course is None else _money(item.manual_course)
            lines.append(
                f"{item.key}: {item.label} | �����樥�� {item.coefficient} | "
                f"��筮� ���� {manual} | �������� {_money(item.markup)}"
            )
        await message.answer("\n".join(lines))

    @router.message(Command("setmode"))
    async def set_mode(message: Message) -> None:
        if rate_book is None or not _is_admin(message, admin_ids):
            return
        parts = (message.text or "").split()
        if len(parts) != 2:
            await message.answer("��ଠ�: /setmode formula|manual")
            return
        try:
            rate_book.set_mode(parts[1])
        except ValueError as exc:
            await message.answer(str(exc))
            return
        await message.answer(f"����� ��࠭�: {rate_book.mode}")

    @router.message(Command("setcoefficient"))
    async def set_coefficient(message: Message) -> None:
        if rate_book is None or not _is_admin(message, admin_ids):
            return
        parts = (message.text or "").split()
        if len(parts) != 3:
            await message.answer("��ଠ�: /setcoefficient <����-���������> <�����樥��>")
            return
        try:
            item = rate_book.update_range(parts[1], coefficient=_decimal_arg(parts[2]))
        except (ValueError, KeyError) as exc:
            await message.answer(f"�訡�� ����ன��: {exc}")
            return
        await message.answer(f"�����樥�� {item.key} ��࠭�: {item.coefficient}")

    @router.message(Command("setcourse"))
    async def set_course(message: Message) -> None:
        if rate_book is None or not _is_admin(message, admin_ids):
            return
        parts = (message.text or "").split()
        if len(parts) != 3:
            await message.answer("��ଠ�: /setcourse <����-���������> <����>")
            return
        try:
            item = rate_book.update_range(parts[1], manual_course=_decimal_arg(parts[2]))
        except (ValueError, KeyError) as exc:
            await message.answer(f"�訡�� ����ன��: {exc}")
            return
        await message.answer(f"��筮� ���� {item.key} ��࠭�: {_money(item.manual_course or Decimal('0'))}")

    @router.message(Command("setmarkup"))
    async def set_markup(message: Message) -> None:
        if rate_book is None or not _is_admin(message, admin_ids):
            return
        parts = (message.text or "").split()
        if len(parts) != 3:
            await message.answer("��ଠ�: /setmarkup <����-���������> <��������>")
            return
        try:
            item = rate_book.update_range(parts[1], markup=_decimal_arg(parts[2]))
        except (ValueError, KeyError) as exc:
            await message.answer(f"�訡�� ����ன��: {exc}")
            return
        await message.answer(f"�������� {item.key} ��࠭���: {_money(item.markup)}")

    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    return dispatcher


async def run_bot(bot: Bot, dispatcher: Dispatcher) -> None:
    try:
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()

