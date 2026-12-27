import asyncio
import logging
from typing import Any

from .config import Settings, detect_worker_dependencies, select_worker_mode
from .http_api import run_api_server
from .inventory import Inventory


async def process_order(
    order,
    funpay: Any,
    inventory: Inventory,
    bot: Any,
    admin_ids: frozenset[int],
    delivery_retries: int = 3,
    delivery_retry_base_seconds: float = 1.0,
) -> None:
    description = str(getattr(order, "description", ""))
    buyer = str(getattr(order, "buyer_username", ""))
    order_id = str(getattr(order, "id", "unknown"))
    if order_id == "unknown":
        raise ValueError("FunPay order is missing a stable order ID")
    inventory.ensure_order(order_id, description, buyer)
    existing = inventory.get_order(order_id)
    if existing is not None and existing["status"] == "delivered":
        logging.getLogger(__name__).info("Skipping already delivered order %s", order_id)
        return

    reserved = inventory.reserve_for_order(order_id, description)
    if reserved is None:
        current = inventory.get_order(order_id)
        if current is not None and current["status"] == "out_of_stock":
            await funpay.send_to_buyer_async(
                buyer,
                "Заказ получен, но подходящий товар временно закончился. "
                "Продавец уже получил уведомление.",
            )
        for admin_id in admin_ids:
            await bot.send_message(
                chat_id=admin_id,
                text=f"Нет товара для заказа {order_id}. Лот: {description}",
            )
        return

    last_error = ""
    delivered = False
    for attempt in range(max(1, delivery_retries)):
        attempt_id = inventory.begin_delivery_attempt(order_id)
        try:
            await funpay.send_to_buyer_async(
                buyer, f"Спасибо за заказ!\n\nТвой товар:\n{reserved.gift}"
            )
            inventory.finish_delivery_attempt(attempt_id, "succeeded")
            delivered = inventory.commit_delivery(order_id, reserved.token)
            if delivered:
                break
            last_error = "Не удалось подтвердить выдачу в SQLite"
            logging.getLogger(__name__).error(
                "Delivery for order %s is ambiguous; reservation kept for reconciliation",
                order_id,
            )
            for admin_id in admin_ids:
                await bot.send_message(
                    chat_id=admin_id,
                    text=f"Требуется ручная проверка заказа {order_id}: выдача могла пройти, но статус не записался.",
                )
            return
        except asyncio.CancelledError:
            raise
        except Exception as error:
            last_error = str(error)
            inventory.finish_delivery_attempt(attempt_id, "failed", last_error)
            if attempt + 1 < max(1, delivery_retries):
                await asyncio.sleep(delivery_retry_base_seconds * (2**attempt))

    if not delivered:
        inventory.rollback_reservation(order_id, reserved.token, last_error or "delivery failed")
        for admin_id in admin_ids:
            await bot.send_message(
                chat_id=admin_id,
                text=f"Не удалось выдать заказ {order_id} после {max(1, delivery_retries)} попыток: {last_error}",
            )
        return

    for admin_id in admin_ids:
        await bot.send_message(
            chat_id=admin_id,
            text=f"Заказ {order_id} выдан покупателю {buyer}. Лот: {reserved.lot_key}",
        )


async def main() -> None:
    settings = Settings.from_environment()
    settings.validate_for_api()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(message)s")

    inventory = Inventory(settings.data_dir / "store.db")
    inventory.import_legacy_json(settings.data_dir / "inventory.json")
    health_state: dict[str, Any] = {
        "status": "degraded",
        "worker_online": False,
        "worker_offline": True,
        "worker_reason": "worker initialization in progress",
    }
    api_task = asyncio.create_task(
        asyncio.to_thread(
            run_api_server,
            settings.api_host,
            settings.api_port,
            inventory.store,
            settings.admin_api_token,
            health_state,
        )
    )

    dependencies = detect_worker_dependencies()
    mode = select_worker_mode(settings, dependencies)
    if mode == "degraded":
        reasons = []
        if not dependencies.available:
            reasons.append(dependencies.reason)
        config_errors = settings.worker_config_errors()
        if config_errors:
            reasons.append("missing worker configuration: " + ", ".join(config_errors))
        health_state.update(
            status="degraded",
            worker_online=False,
            worker_offline=True,
            worker_reason="; ".join(reasons) or "worker requirements unavailable",
        )
        logging.getLogger(__name__).warning(
            "Worker offline; HTTP API and static serving remain available"
        )
        await api_task
        return

    try:
        # Optional packages are imported only after the API is already online.
        from aiogram import Bot

        from .funpay_service import FunPayService
        from .telegram_bot import build_dispatcher, run_bot

        settings.validate_for_run()
        funpay = FunPayService(
            settings.funpay_golden_key,
            settings.funpay_user_agent,
            settings.funpay_poll_seconds,
        )
        bot = Bot(settings.telegram_bot_token)
        dispatcher = build_dispatcher(inventory, settings.telegram_admin_ids)
        health_state.update(
            status="ok",
            worker_online=True,
            worker_offline=False,
            worker_reason=None,
        )

        async def handle_order(order) -> None:
            await process_order(
                order,
                funpay,
                inventory,
                bot,
                settings.telegram_admin_ids,
                settings.delivery_retries,
                settings.delivery_retry_base_seconds,
            )

        await asyncio.gather(funpay.listen(handle_order), run_bot(bot, dispatcher), api_task)
    except asyncio.CancelledError:
        api_task.cancel()
        await asyncio.gather(api_task, return_exceptions=True)
        raise
    except Exception as error:
        # Do not include exception text: network/client errors can contain
        # request details. The type is enough for health and logs.
        health_state.update(
            status="degraded",
            worker_online=False,
            worker_offline=True,
            worker_reason=f"worker startup failed: {type(error).__name__}",
        )
        logging.getLogger(__name__).error(
            "Worker startup failed (%s); HTTP API and static serving remain available",
            type(error).__name__,
        )
        await api_task


if __name__ == "__main__":
    asyncio.run(main())

