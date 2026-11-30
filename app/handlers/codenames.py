"""Codenames group-room gameplay with private spymaster key cards."""
from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from app.games.codenames.game import new_game, reveal
from app.services.rooms import finish_room, get_room_by_id, update_room_state
from app.services.sessions import record_game_result
from app.services.users import upsert_user

router = Router(name="codenames")
ROLE_ICON = {"red": "🔴", "blue": "🔵", "neutral": "⬜", "assassin": "💀"}


def _board_markup(room_id: int, state: dict) -> InlineKeyboardMarkup:
    rows = []
    for row in range(5):
        buttons = []
        for col in range(5):
            index = row * 5 + col
            label = state["words"][index]
            if state["revealed"][index]:
                label = f"{ROLE_ICON[state['roles'][index]]} {label}"
            buttons.append(InlineKeyboardButton(text=label, callback_data=f"code:guess:{room_id}:{index}"))
        rows.append(buttons)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _board_text(state: dict, note: str = "") -> str:
    red = state["red_remaining"]
    blue = state["blue_remaining"]
    return (
        "🕵️ <b>PUFFIN CODENAMES</b>\n"
        f"🔴 Kırmızı: {red} | 🔵 Mavi: {blue}\n"
        f"Sıra: {'🔴 Kırmızı' if state['turn'] == 'red' else '🔵 Mavi'}"
        + (f"\n{note}" if note else "")
    )


async def launch_codenames(bot, room, state: dict, message_id: int) -> None:
    ordered = sorted(room.players, key=lambda p: p.seat_no)
    red_players = [p.user_id for i, p in enumerate(ordered) if i % 2 == 0]
    blue_players = [p.user_id for i, p in enumerate(ordered) if i % 2 == 1]
    state["team_by_user"] = {
        **{str(uid): "red" for uid in red_players},
        **{str(uid): "blue" for uid in blue_players},
    }
    state["spymasters"] = {"red": red_players[0], "blue": blue_players[0]}
    state["chat_id"] = room.chat_id
    state["group_message_id"] = message_id
    await update_room_state(room.id, state)
    await bot.edit_message_text(
        _board_text(state), chat_id=room.chat_id, message_id=message_id,
        reply_markup=_board_markup(room.id, state),
    )
    key_rows = []
    for row in range(5):
        key_rows.append(" ".join(ROLE_ICON[state["roles"][row * 5 + col]] for col in range(5)))
    key_text = "🔐 <b>Gizli ajan anahtarı</b>\n" + "\n".join(key_rows) + "\nBu haritayı takımınla paylaşma."
    for team, user_id in state["spymasters"].items():
        from app.db.session import SessionLocal
        from app.db.models import User
        from sqlalchemy import select
        async with SessionLocal() as db:
            telegram_id = await db.scalar(select(User.telegram_user_id).where(User.id == user_id))
        if telegram_id:
            try:
                await bot.send_message(telegram_id, f"{'🔴' if team == 'red' else '🔵'} {key_text}")
            except Exception:
                await bot.send_message(room.chat_id, "⚠️ Spymaster bota /start göndermeli; gizli anahtar özelden iletilemedi.")


@router.callback_query(F.data.startswith("code:guess:"))
async def codenames_guess(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        return
    _, _, room_id_s, index_s = callback.data.split(":")
    room_id, index = int(room_id_s), int(index_s)
    user = await upsert_user(callback.from_user)
    room = await get_room_by_id(room_id)
    if room is None or room.game_code != "codenames" or room.status.value != "active":
        await callback.answer("Aktif Codenames oyunu bulunamadı.", show_alert=True)
        return
    state = room.state or {}
    team = state["team_by_user"].get(str(user.id))
    if team != state["turn"] or user.id in state["spymasters"].values():
        await callback.answer("Bu hamleyi şu anda yapamazsın.", show_alert=True)
        return
    try:
        reveal(state, index, team)
    except ValueError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    if state["status"] == "finished":
        await finish_room(room_id, state)
        for player_id in state["team_by_user"]:
            pid = int(player_id)
            await record_game_result(pid, "codenames", "win" if state["team_by_user"][player_id] == state["winner"] else "loss")
        await callback.bot.edit_message_text(
            _board_text(state, f"🏆 Kazanan takım: {'Kırmızı' if state['winner'] == 'red' else 'Mavi'}"),
            chat_id=room.chat_id, message_id=state["group_message_id"],
            reply_markup=_board_markup(room_id, state),
        )
    else:
        await update_room_state(room_id, state)
        await callback.bot.edit_message_text(
            _board_text(state), chat_id=room.chat_id, message_id=state["group_message_id"],
            reply_markup=_board_markup(room_id, state),
        )
    await callback.answer("Kart açıldı.")
