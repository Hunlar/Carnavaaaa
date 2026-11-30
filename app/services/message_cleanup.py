"""Best-effort cleanup of ordinary bot and command messages in Telegram groups.

Messages with inline keyboards are deliberately excluded because they may be
active game controls. Private-chat messages are never touched.
"""
import asyncio
import logging
from typing import Any, Awaitable, Callable

from aiogram import Bot
from aiogram.methods import TelegramMethod
from aiogram.types import Message, TelegramObject
from aiogram import BaseMiddleware

log = logging.getLogger(__name__)
_DELETE_AFTER_SECONDS = 10


async def _delete_later(bot: Bot, chat_id: int, message_id: int) -> None:
    await asyncio.sleep(_DELETE_AFTER_SECONDS)
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except Exception as exc:
        log.debug("Could not auto-delete message %s in %s: %s", message_id, chat_id, exc)


class GroupBotMessageCleanup:
    """Aiogram session middleware for outgoing Telegram API calls."""

    async def __call__(self, make_request, bot: Bot, method: TelegramMethod):
        result = await make_request(bot, method)
        if isinstance(result, Message):
            message = result
            if (
                message.chat.type in {"group", "supergroup"}
                and message.from_user is not None
                and message.from_user.is_bot
                and message.reply_markup is None
            ):
                asyncio.create_task(_delete_later(bot, message.chat.id, message.message_id))
        return result


class GroupCommandMessageCleanup(BaseMiddleware):
    """Delete handled slash-command messages in groups after the handler runs."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        result = await handler(event, data)
        if (
            isinstance(event, Message)
            and event.chat.type in {"group", "supergroup"}
            and ((event.text or event.caption or "").lstrip().startswith("/"))
        ):
            bot = data.get("bot")
            if bot is not None:
                asyncio.create_task(_delete_later(bot, event.chat.id, event.message_id))
        return result
