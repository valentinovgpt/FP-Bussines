import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

logger = logging.getLogger(__name__)
OrderHandler = Callable[[Any], Awaitable[None]]


class FunPayService:
    def __init__(self, golden_key: str, user_agent: str, poll_seconds: int) -> None:
        # Import only when full worker mode is selected. This keeps the HTTP
        # API and static storefront available on minimal installations.
        from FunPayAPI import Account, Runner, enums

        self.account = Account(golden_key, user_agent=user_agent).get()
        self.runner = Runner(self.account)
        self.poll_seconds = poll_seconds
        self._event_types = enums.EventTypes

    async def listen(self, handler: OrderHandler) -> None:
        logger.info("FunPay account connected as %s", self.account.username)
        event_queue: asyncio.Queue[Any] = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def receive_events() -> None:
            retry_delay = float(self.poll_seconds)
            while True:
                try:
                    for event in self.runner.listen(requests_delay=self.poll_seconds):
                        if event.type is self._event_types.NEW_ORDER:
                            loop.call_soon_threadsafe(event_queue.put_nowait, event.order)
                        retry_delay = float(self.poll_seconds)
                except Exception:
                    logger.exception("FunPay event loop failed, retrying")
                    import time

                    time.sleep(retry_delay)
                    retry_delay = min(retry_delay * 2, 60.0)

        listener_task = asyncio.create_task(asyncio.to_thread(receive_events))
        try:
            while True:
                order = await event_queue.get()
                try:
                    await handler(order)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logger.exception("Order handler failed; listener remains active")
        finally:
            listener_task.cancel()
            await asyncio.gather(listener_task, return_exceptions=True)

    def send_to_buyer(self, buyer_username: str, text: str) -> None:
        chat = self.account.get_chat_by_name(buyer_username, True)
        self.account.send_message(chat.id, text)

    async def send_to_buyer_async(self, buyer_username: str, text: str) -> None:
        """Keep blocking FunPay I/O off the Telegram/event loop."""
        await asyncio.to_thread(self.send_to_buyer, buyer_username, text)

