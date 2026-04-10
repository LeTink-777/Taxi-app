"""
Global anti-flood middleware for the aiogram Dispatcher.
Silently drops updates from users who exceed the rate limit.
"""
import time
import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

logger = logging.getLogger(__name__)

# 10 messages per 10 seconds per user
_LIMIT  = 10
_WINDOW = 10.0

_history: dict[int, list[float]] = {}


class AntiFloodMiddleware(BaseMiddleware):
    """
    Outer middleware — registered on dp.update so it catches every update type
    (messages, callbacks, inline queries, …).
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None:
            return await handler(event, data)

        uid = user.id
        now = time.monotonic()
        history = [t for t in _history.get(uid, []) if now - t < _WINDOW]

        if len(history) >= _LIMIT:
            _history[uid] = history
            from bot.security_log import log_security_event
            await log_security_event(
                "rate_limit_exceeded", uid,
                f"bot flood: {len(history)} updates in {_WINDOW}s — dropped",
            )
            return  # silently ignore

        history.append(now)
        _history[uid] = history
        return await handler(event, data)
