"""Best-effort cleanup of ordinary bot messages in Telegram groups.

Messages with inline keyboards are deliberately excluded because they may be
active game controls. User messages and private-chat messages are never touched.
"""
import asyncio
import logging

from aiogram import Bot
from aiogram.methods import TelegramMethod
from aiogram.types import Message

log = logging.getLogger(__name__)
_DELETE_AFTER_SECONDS = 10
_LAST_PLAIN_MESSAGE: dict[int, int] = {}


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
                # Keep only the latest plain informational bot message in each group.
                # Messages with inline keyboards (active game controls) are never touched.
                previous_id = _LAST_PLAIN_MESSAGE.get(message.chat.id)
                _LAST_PLAIN_MESSAGE[message.chat.id] = message.message_id
                if previous_id is not None:
                    asyncio.create_task(self._delete_later(bot, message.chat.id, previous_id))
                asyncio.create_task(self._delete_later(bot, message.chat.id, message.message_id))
        return result

    @staticmethod
    async def _delete_later(bot: Bot, chat_id: int, message_id: int) -> None:
        await asyncio.sleep(_DELETE_AFTER_SECONDS)
        try:
            await bot.delete_message(chat_id=chat_id, message_id=message_id)
        except Exception as exc:
            log.debug("Could not auto-delete bot message %s in %s: %s", message_id, chat_id, exc)
