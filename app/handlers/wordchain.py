"""Telegram group interface for Turkish word-chain rooms."""
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.games.wordchain.game import play_word
from app.services.rooms import finish_room, get_room, update_room_state
from app.services.sessions import record_game_result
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


@router.message(Command("wordstop"))
async def wordchain_stop(message: Message) -> None:
    if not message.from_user:
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Kullanım: /wordstop ODA_KODU")
        return
    room = await get_room(parts[1])
    if room is None or room.game_code != "wordchain" or room.status.value != "active":
        await message.answer("Aktif kelime zinciri odası bulunamadı.")
        return
    user = await upsert_user(message.from_user)
    state = room.state or {}
    if user.id != state.get("owner_user_id"):
        await message.answer("Oyunu yalnızca oda sahibi bitirebilir.")
        return
    highest = max(state["scores"].values())
    winners = [int(pid) for pid, score in state["scores"].items() if score == highest]
    state["status"] = "finished"
    state["winner"] = winners[0] if len(winners) == 1 else None
    await finish_room(room.id, state)
    for player_id in state["players"]:
        result = "draw" if state["winner"] is None else ("win" if player_id == state["winner"] else "loss")
        await record_game_result(player_id, "wordchain", result)
    await message.answer("🏁 Kelime zinciri tamamlandı. " + ("Berabere!" if state["winner"] is None else f"Kazanan oyuncu: {state['players'].index(state['winner']) + 1}"))
