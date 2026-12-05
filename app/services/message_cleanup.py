"""Best-effort cleanup of ordinary bot and menu messages in Telegram groups.

Only newly sent messages are considered. Edited game boards are never scheduled
for deletion, even if Telegram omits their existing inline keyboard in the edit
response. Active game and invitation keyboards are preserved.
"""
import asyncio
import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Bot
from aiogram.methods import TelegramMethod
from aiogram.types import Message, TelegramObject

log = logging.getLogger(__name__)
_DELETE_AFTER_SECONDS = 10


async def _delete_later(bot: Bot, chat_id: int, message_id: int) -> None:
    await asyncio.sleep(_DELETE_AFTER_SECONDS)
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except Exception as exc:
        log.debug("Could not auto-delete message %s in %s: %s", message_id, chat_id, exc)


def _is_menu_message(message: Message) -> bool:
    """Recognize navigation/game-selection menus without matching game boards."""
    markup = message.reply_markup
    if markup is None or not getattr(markup, "inline_keyboard", None):
        return False
    for row in markup.inline_keyboard:
        for button in row:
            data = button.callback_data or ""
            if data.startswith(("menu:", "game:", "wordhunt:")):
                return True
    return False


class GroupBotMessageCleanup:
    """Aiogram session middleware for newly sent bot messages."""

    async def __call__(self, make_request, bot: Bot, method: TelegramMethod):
        result = await make_request(bot, method)

        # EditMessageText/EditMessageReplyMarkup can return a Message whose
        # reply_markup is absent from the response. Treating that as a new
        # plain message deleted active game boards after the cleanup delay.
        is_new_message = method.__class__.__name__.startswith("Send")
        if is_new_message and isinstance(result, Message):
            message = result
            if (
                message.chat.type in {"group", "supergroup"}
                and message.from_user is not None
                and message.from_user.is_bot
                # Polls and quiz polls are durable group content, not disposable UI.
                and message.poll is None
                # Keep Word Hunt round prompts and final scoreboards visible.
                and "APEX | KELİME AVI" not in (message.text or message.caption or "")
                and (message.reply_markup is None or _is_menu_message(message))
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
