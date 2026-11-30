"""Telegram group interface for Turkish word-chain rooms."""
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.games.wordchain.game import play_word
from app.services.rooms import get_room, update_room_state
from app.services.users import upsert_user

router = Router(name="wordchain")


def _board(state: dict) -> str:
    recent = state["words"][-8:]
    lines = [f"{i + 1}. {word}" for i, word in enumerate(recent)]
    player_index = state["turn"] + 1
    return (
        "🔤 *PUFFIN KELİME ZİNCİRİ*\n"
        + "\n".join(lines)
        + f"\n\nSıradaki: Oyuncu {player_index}"
        + f"\nSon harf: *{state['words'][-1][-1].upper()}*"
        + "\nKelime göndermek için: /word ODA_KODU kelime"
    )


async def launch_wordchain(bot, room, state: dict, message_id: int) -> None:
    state["chat_id"] = room.chat_id
    state["group_message_id"] = message_id
    await update_room_state(room.id, state)
    await bot.edit_message_text(_board(state), chat_id=room.chat_id, message_id=message_id)


@router.message(Command("word"))
async def wordchain_play(message: Message) -> None:
    if not message.from_user:
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) != 3:
        await message.answer("Kullanım: /word ODA_KODU kelime")
        return
    room = await get_room(parts[1])
    if room is None or room.game_code != "wordchain" or room.status.value != "active":
        await message.answer("Aktif kelime zinciri odası bulunamadı.")
        return
    if message.chat.id != room.chat_id:
        await message.answer("Kelimeyi oyunun bulunduğu gruptan göndermelisin.")
        return
    user = await upsert_user(message.from_user)
    state = room.state or {}
    try:
        play_word(state, user.id, parts[2])
    except ValueError as exc:
        await message.reply(str(exc))
        return
    await update_room_state(room.id, state)
    await message.bot.edit_message_text(
        _board(state), chat_id=room.chat_id, message_id=state["group_message_id"],
    )
    await message.answer("✅ Kelime kabul edildi.")


@router.message(Command("wordchain"))
async def wordchain_help(message: Message) -> None:
    await message.answer("Kelime zinciri için grupta /room wordchain group yaz. Her oyuncu sırayla önceki kelimenin son harfiyle başlayan yeni bir kelime yazar. Hamle: /word ODA_KODU kelime.")
