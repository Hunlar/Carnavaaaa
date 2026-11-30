from aiogram.enums import ButtonStyle
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.i18n.languages import LANGUAGE_CHOICES


def language_keyboard(lang: dict[str, str], chat_type=None, callback_prefix: str = "lang") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for label, code in LANGUAGE_CHOICES.items():
        builder.button(text=label, callback_data=f"{callback_prefix}:{code}:{label}")
    builder.button(text=lang["main-back"], callback_data="menu:profile", style=ButtonStyle.SUCCESS, icon_custom_emoji_id="5210956306952758910")
    builder.adjust(3, 1)
    return builder.as_markup()

