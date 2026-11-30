"""Telegram custom-emoji pack loader and message helper.

Pack identifiers come from the public t.me/addemoji links supplied for Puffin.
If a pack is unavailable to the Bot API, the message safely falls back to Unicode.
"""
import logging
from aiogram import Bot
from aiogram.types import FSInputFile, Message, MessageEntity

log = logging.getLogger(__name__)

PACKS = (
    "Coconut_1bb0_by_fStikBot",
    "FunnyPublicPack",
    "gamesbyrockstar",
    "ftteam_by_TgEmodziBot",
    "sti_8a5ac_by_MoiStikiBot",
)
_FALLBACKS = ("🥥", "😂", "🎮", "✨", "🐧")
_cache: dict[str, str | None] | None = None


async def load_pack_emoji_ids(bot: Bot) -> dict[str, str | None]:
    global _cache
    if _cache is not None:
        return _cache
    _cache = {}
    for pack in PACKS:
        try:
            sticker_set = await bot.get_sticker_set(name=pack)
            emoji_id = next(
                (sticker.custom_emoji_id for sticker in sticker_set.stickers
                 if getattr(sticker, "custom_emoji_id", None)
                 and (getattr(sticker, "is_animated", False) or getattr(sticker, "is_video", False))),
                None,
            )
            if emoji_id is None:
                emoji_id = next(
                    (sticker.custom_emoji_id for sticker in sticker_set.stickers
                     if getattr(sticker, "custom_emoji_id", None)),
                    None,
                )
            _cache[pack] = emoji_id
            if emoji_id is None:
                log.warning("No custom emoji IDs found in pack %s", pack)
        except Exception as exc:
            _cache[pack] = None
            log.warning("Could not load Telegram emoji pack %s: %s", pack, exc)
    return _cache


async def send_pack_emoji_message(
    message: Message,
    text: str,
    *,
    reply_markup=None,
) -> Message:
    """Prefix a message with one emoji from each supplied pack, when available."""
    ids = await load_pack_emoji_ids(message.bot)
    prefix = "".join(_FALLBACKS)
    full_text = f"{prefix}\n{text}"
    entities = []
    offset = 0
    for fallback, pack in zip(_FALLBACKS, PACKS):
        emoji_id = ids.get(pack)
        if emoji_id:
            entities.append(MessageEntity(
                type="custom_emoji",
                offset=offset,
                length=len(fallback.encode("utf-16-le")) // 2,
                custom_emoji_id=emoji_id,
            ))
        offset += len(fallback.encode("utf-16-le")) // 2
    return await message.answer(
        full_text,
        entities=entities or None,
        parse_mode=None,
        reply_markup=reply_markup,
    )


async def send_pack_emoji_photo(
    message: Message,
    photo: str | FSInputFile,
    text: str,
    *,
    reply_markup=None,
) -> Message:
    """Send a banner photo with pack custom emojis in its caption."""
    ids = await load_pack_emoji_ids(message.bot)
    prefix = "".join(_FALLBACKS)
    caption = f"{prefix}\\n{text}"
    entities = []
    offset = 0
    for fallback, pack in zip(_FALLBACKS, PACKS):
        emoji_id = ids.get(pack)
        if emoji_id:
            entities.append(MessageEntity(
                type="custom_emoji",
                offset=offset,
                length=len(fallback.encode("utf-16-le")) // 2,
                custom_emoji_id=emoji_id,
            ))
        offset += len(fallback.encode("utf-16-le")) // 2
    return await message.answer_photo(
        photo=photo,
        caption=caption,
        caption_entities=entities or None,
        parse_mode=None,
        reply_markup=reply_markup,
    )
