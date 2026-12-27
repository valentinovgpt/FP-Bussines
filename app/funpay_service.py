import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from FunPayAPI import Account, Runner, enums


logger = logging.getLogger(__name__)
OrderHandler = Callable[[Any], Awaitable[None]]


class FunPayService:
    def __init__(self, golden_key: str, user_agent: str, poll_seconds: int) -> None:
        self.account = Account(golden_key, user_agent=user_agent).get()
        self.runner = Runner(self.account)
        self.poll_seconds = poll_seconds

    async def listen(self, handler: OrderHandler) -> None:
        logger.info("FunPay account connected as %s", self.account.username)
        event_queue: asyncio.Queue[Any] = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def receive_events() -> None:
            while True:
                try:
                    for event in self.runner.listen(requests_delay=self.poll_seconds):
                        if event.type is enums.EventTypes.NEW_ORDER:
                            loop.call_soon_threadsafe(event_queue.put_nowait, event.order)
                except Exception:
                    logger.exception("FunPay event loop failed, retrying")
                    import time

                    time.sleep(self.poll_seconds)

        asyncio.create_task(asyncio.to_thread(receive_events))
        while True:
            order = await event_queue.get()
            await handler(order)

    def send_to_buyer(self, buyer_username: str, text: str) -> None:
        chat = self.account.get_chat_by_name(buyer_username, True)
        self.account.send_message(chat.id, text)

