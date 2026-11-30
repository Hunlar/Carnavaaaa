import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.i18n.translator import set_active_chat_language, reset_active_chat_language
from app.services.group_languages import get_group_language

logger = logging.getLogger(__name__)


class NullGuardMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, CallbackQuery):
            if event.from_user is None or event.message is None:
                return
        elif isinstance(event, Message):
            if event.from_user is None:
                return
        chat = event.message.chat if isinstance(event, CallbackQuery) and event.message else event.chat if isinstance(event, Message) else None
        language = None
        if chat is not None and chat.type in ("group", "supergroup"):
            try:
                language = await get_group_language(chat.id)
            except Exception:
                logger.exception("Failed to load group language for chat %s", chat.id)
                language = None
        token = set_active_chat_language(language)
        try:
            return await handler(event, data)
        finally:
            reset_active_chat_language(token)
