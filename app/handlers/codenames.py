"""Codenames group gameplay with private spymaster keys and public clues."""
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.games.codenames.game import new_game, reveal
from app.services.rooms import finish_room, get_room, get_room_by_id, update_room_state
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


def _board_text(state: dict) -> str:
    clue = state.get("clue")
    clue_line = f"\nİpucu: {clue['word']} ({clue['count']})" if clue else "\nİpucu bekleniyor"
    return (
        "🕵️ *PUFFIN CODENAMES*\n"
        f"🔴 Kırmızı: {state['red_remaining']} | 🔵 Mavi: {state['blue_remaining']}\n"
        f"Sıra: {'🔴 Kırmızı' if state['turn'] == 'red' else '🔵 Mavi'}"
        + clue_line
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
    state["clue"] = None
    state["guesses_left"] = 0
    state["chat_id"] = room.chat_id
    state["group_message_id"] = message_id
    await update_room_state(room.id, state)
    await bot.edit_message_text(
        _board_text(state), chat_id=room.chat_id, message_id=message_id,
        reply_markup=_board_markup(room.id, state),
    )
    key_rows = [
        " ".join(ROLE_ICON[state["roles"][row * 5 + col]] for col in range(5))
        for row in range(5)
    ]
    key_text = "🔐 *Gizli ajan anahtarı*\n" + "\n".join(key_rows) + "\nBu haritayı takımınla paylaşma."
    from app.db.session import SessionLocal
    from app.db.models import User
    from sqlalchemy import select
    for team, user_id in state["spymasters"].items():
        async with SessionLocal() as db:
            telegram_id = await db.scalar(select(User.telegram_user_id).where(User.id == user_id))
        if telegram_id:
            try:
                await bot.send_message(telegram_id, f"{'🔴' if team == 'red' else '🔵'} {key_text}")
            except Exception:
                await bot.send_message(room.chat_id, "⚠️ Baş ajan bota /start göndermeli; gizli anahtar özelden iletilemedi.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🤖 Puffin Game Box'ı aç", url="https://t.me/PuffinGameBot?start=codenames")]]))


@router.message(Command("clue"))
async def codenames_clue(message: Message) -> None:
    if not message.from_user:
        return
    parts = (message.text or "").split(maxsplit=3)
    if len(parts) != 4 or not parts[3].isdigit():
        await message.answer("Kullanım: /clue ODA_KODU İPUCU SAYI")
        return
    room = await get_room(parts[1])
    if room is None or room.game_code != "codenames" or room.status.value != "active":
        await message.answer("Aktif Codenames odası bulunamadı.")
        return
    user = await upsert_user(message.from_user)
    state = room.state or {}
    team = state["team_by_user"].get(str(user.id))
    count = int(parts[3])
    if team != state["turn"] or state["spymasters"].get(team) != user.id:
        await message.answer("İpucunu yalnızca sıradaki takımın baş ajanı verebilir.")
        return
    if not parts[2].isalpha() or not 1 <= count <= 9 or state.get("clue") is not None:
        await message.answer("İpucu tek kelime olmalı, sayı 1–9 arasında olmalı ve önceki ipucu tamamlanmalı.")
        return
    state["clue"] = {"word": parts[2][:40], "count": count}
    state["guesses_left"] = count + 1
    await update_room_state(room.id, state)
    await message.bot.edit_message_text(
        _board_text(state), chat_id=room.chat_id,
        message_id=state["group_message_id"], reply_markup=_board_markup(room.id, state),
    )
    await message.answer("İpucu takıma gönderildi.")


@router.message(Command("stopguess"))
async def codenames_stop_guess(message: Message) -> None:
    if not message.from_user:
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Kullanım: /stopguess ODA_KODU")
        return
    room = await get_room(parts[1])
    if room is None or room.game_code != "codenames" or room.status.value != "active":
        await message.answer("Aktif Codenames odası bulunamadı.")
        return
    user = await upsert_user(message.from_user)
    state = room.state or {}
    team = state["team_by_user"].get(str(user.id))
    if team != state["turn"] or user.id in state["spymasters"].values():
        await message.answer("Bu turu yalnızca sıradaki takımın saha ajanları bitirebilir.")
        return
    if not state.get("clue"):
        await message.answer("Önce baş ajan ipucu vermeli.")
        return
    state["clue"] = None
    state["guesses_left"] = 0
    state["turn"] = "blue" if team == "red" else "red"
    await update_room_state(room.id, state)
    await message.bot.edit_message_text(
        _board_text(state), chat_id=room.chat_id,
        message_id=state["group_message_id"], reply_markup=_board_markup(room.id, state),
    )
    await message.answer("Takım turu bitirdi.")


@router.callback_query(F.data.startswith("code:guess:"))
async def codenames_guess(callback: CallbackQuery) -> None:
    if not callback.from_user:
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
    if state.get("clue") is None or state.get("guesses_left", 0) <= 0:
        await callback.answer("Önce baş ajan /clue ile ipucu vermeli.", show_alert=True)
        return
    role = state["roles"][index]
    try:
        reveal(state, index, team)
    except ValueError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    if state["status"] == "finished":
        await finish_room(room_id, state)
        for player_key, player_team in state["team_by_user"].items():
            result = "win" if player_team == state["winner"] else "loss"
            await record_game_result(int(player_key), "codenames", result)
        await callback.bot.edit_message_text(
            _board_text(state) + f"\n\n🏆 Kazanan takım: {'Kırmızı' if state['winner'] == 'red' else 'Mavi'}",
            chat_id=room.chat_id, message_id=state["group_message_id"],
            reply_markup=_board_markup(room_id, state),
        )
    else:
        if role == team:
            state["guesses_left"] = max(0, state.get("guesses_left", 1) - 1)
            if state["guesses_left"] == 0:
                state["turn"] = "blue" if team == "red" else "red"
                state["clue"] = None
        else:
            state["clue"] = None
            state["guesses_left"] = 0
        await update_room_state(room_id, state)
        await callback.bot.edit_message_text(
            _board_text(state), chat_id=room.chat_id, message_id=state["group_message_id"],
            reply_markup=_board_markup(room_id, state),
        )
    await callback.answer("Kart açıldı.")
