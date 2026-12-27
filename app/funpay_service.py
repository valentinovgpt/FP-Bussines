import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from FunPayAPI import Account, Runner, enums


logger = logging.getLogger(__name__)
OrderHandler = Callable[[Any], Awaitable[None]]


class FunPayService:
    def __init__(self, golden_key: str, user_agent: str, poll_seconds: int) -> None:
        if not golden_key.strip():
            raise ValueError("FUNPAY_GOLDEN_KEY не может быть пустым")
        if poll_seconds <= 0:
            raise ValueError("poll_seconds должен быть положительным")
        self.account = Account(golden_key, user_agent=user_agent).get()
        self.runner = Runner(self.account)
        self.poll_seconds = poll_seconds
        self._listener_task: asyncio.Task[None] | None = None
        self._stop_event: asyncio.Event | None = None

    async def listen(self, handler: OrderHandler) -> None:
        logger.info("FunPay account connected as %s", self.account.username)
        event_queue: asyncio.Queue[Any] = asyncio.Queue()
        loop = asyncio.get_running_loop()
        self._stop_event = asyncio.Event()

        def receive_events() -> None:
            while not self._stop_event or not self._stop_event.is_set():
                try:
                    for event in self.runner.listen(requests_delay=self.poll_seconds):
                        if event.type == enums.EventTypes.NEW_ORDER:
                            loop.call_soon_threadsafe(event_queue.put_nowait, event.order)
                        if self._stop_event and self._stop_event.is_set():
                            return
                except Exception:
                    logger.exception("FunPay event loop failed, retrying")
                    time.sleep(self.poll_seconds)

        self._listener_task = asyncio.create_task(asyncio.to_thread(receive_events))
        try:
            while True:
                order = await event_queue.get()
                await handler(order)
        except asyncio.CancelledError:
            raise
        finally:
            if self._stop_event:
                self._stop_event.set()
            if self._listener_task:
                await asyncio.gather(self._listener_task, return_exceptions=True)
                self._listener_task = None

    def send_to_buyer(
        self, buyer_username: str, text: str, chat_id: int | str | None = None
    ) -> None:
        chat = self.account.get_chat_by_name(buyer_username, True)
        if chat is None and chat_id is not None:
            chat = chat_id
        if chat is None:
            raise RuntimeError(f"Не найден чат покупателя {buyer_username!r}")
        resolved_chat_id = getattr(chat, "id", chat)
        self.account.send_message(resolved_chat_id, text)

