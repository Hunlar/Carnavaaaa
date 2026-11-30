"""Telegram group interface for Taboo; clue cards are private to each speaker."""
from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select

from app.db.models import User
from app.db.session import SessionLocal
from app.games.taboo.game import current_card, current_speaker, score_card
from app.services.rooms import finish_room, get_room_by_id, update_room_state
from app.services.sessions import record_game_result
from app.services.users import upsert_user

router = Router(name="taboo")


def _controls(room_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Doğru", callback_data=f"taboo:correct:{room_id}"),
            InlineKeyboardButton(text="⏭ Pas", callback_data=f"taboo:pass:{room_id}"),
        ],
        [InlineKeyboardButton(text="🚫 Yasak kelime", callback_data=f"taboo:violation:{room_id}")],
    ])


def _summary(state: dict) -> str:
    team = "🔴 Kırmızı" if state["turn"] == "red" else "🔵 Mavi"
    return (
        "🤐 *PUFFIN TABU*\n"
        f"🔴 Kırmızı: {state['scores']['red']} puan\n"
        f"🔵 Mavi: {state['scores']['blue']} puan\n"
        f"Sıra: {team}\n"
        "Anlatıcı kelimeyi özel mesajından görür; takım arkadaşları doğru/pas/ihlal butonlarını kullanır."
    )


async def _send_card(bot, room, state: dict) -> None:
    speaker = current_speaker(state)
    card = current_card(state)
    if card is None:
        return
    async with SessionLocal() as db:
        telegram_id = await db.scalar(select(User.telegram_user_id).where(User.id == speaker))
    if not telegram_id:
        return
    forbidden = "\n".join(f"• {word}" for word in card["forbidden"])
    try:
        await bot.send_message(
            telegram_id,
            f"🎤 *Anlatıcı sensin!*\n\n*{card['word']}*\n\nYasak kelimeler:\n{forbidden}\n\nKelimeyi takımına anlat, yasak kelimeleri kullanma.",
        )
    except Exception:
        await bot.send_message(room.chat_id, "⚠️ Anlatıcı bota /start göndermeli; kart özelden iletilemedi.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🤖 Puffin Game Box'ı aç", url="https://t.me/PuffinGameBot?start=taboo")]]))


async def launch_taboo(bot, room, state: dict, message_id: int) -> None:
    state["chat_id"] = room.chat_id
    state["group_message_id"] = message_id
    await update_room_state(room.id, state)
    await bot.edit_message_text(
        _summary(state), chat_id=room.chat_id, message_id=message_id,
        reply_markup=_controls(room.id),
    )
    await _send_card(bot, room, state)


@router.callback_query(F.data.startswith("taboo:"))
async def taboo_action(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    _, outcome, room_id_s = callback.data.split(":")
    room_id = int(room_id_s)
    user = await upsert_user(callback.from_user)
    room = await get_room_by_id(room_id)
    if room is None or room.game_code != "taboo" or room.status.value != "active":
        await callback.answer("Aktif Tabu oyunu bulunamadı.", show_alert=True)
        return
    state = room.state or {}
    team = "red" if user.id in state["teams"]["red"] else ("blue" if user.id in state["teams"]["blue"] else None)
    if team != state["turn"] or user.id == current_speaker(state):
        await callback.answer("Bu hamleyi takım arkadaşları yapabilir.", show_alert=True)
        return
    try:
        score_card(state, outcome)
    except ValueError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    if state["status"] == "finished":
        await finish_room(room_id, state)
        for team_name, members in state["teams"].items():
            result = "draw" if state["winner"] == "draw" else ("win" if team_name == state["winner"] else "loss")
            for player_id in members:
                await record_game_result(player_id, "taboo", result)
        await callback.bot.edit_message_text(
            _summary(state) + f"\n\n🏆 Sonuç: {state['winner'] or 'Berabere'}",
            chat_id=room.chat_id, message_id=state["group_message_id"], reply_markup=None,
        )
    else:
        await update_room_state(room_id, state)
        await callback.bot.edit_message_text(
            _summary(state), chat_id=room.chat_id, message_id=state["group_message_id"],
            reply_markup=_controls(room_id),
        )
        await _send_card(callback.bot, room, state)
    await callback.answer("Tur tamamlandı.")
