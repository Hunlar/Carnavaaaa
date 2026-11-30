"""Private-hand UNO controls for group and private-chat rooms."""
from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select

from app.db.models import User
from app.db.session import SessionLocal
from app.games.uno.game import current_player, draw_card, pass_turn, play_card, playable_indices
from app.services.rooms import finish_room, get_room_by_id, update_room_state
from app.services.users import upsert_user
from app.services.sessions import record_game_result

router = Router(name="uno")


_COLOR = {"red": "🔴", "yellow": "🟡", "green": "🟢", "blue": "🔵", "wild": "🌈"}
_VALUE = {"skip": "PAS", "reverse": "TERS", "draw2": "+2", "wild": "RENK", "wild_draw4": "+4"}


def _card_label(card: dict) -> str:
    return f"{_COLOR.get(card['color'], '🃏')} {_VALUE.get(card['value'], card['value'])}"


def _hand_keyboard(room_id: int, state: dict, player_id: int) -> InlineKeyboardMarkup:
    hand = state["hands"][str(player_id)]
    rows = []
    if state.get("drawn_this_turn"):
        drawn_index = state.get("drawn_card_index")
        indices = [drawn_index] if isinstance(drawn_index, int) and 0 <= drawn_index < len(hand) else []
    else:
        indices = list(range(len(hand)))
    for start in range(0, len(indices), 3):
        rows.append([
            InlineKeyboardButton(text=_card_label(hand[index]), callback_data=f"uno:play:{room_id}:{index}")
            for index in indices[start:start + 3]
        ])
    rows.append([InlineKeyboardButton(text="🃏 Kart çek", callback_data=f"uno:draw:{room_id}")])
    if state.get("drawn_this_turn"):
        rows.append([InlineKeyboardButton(text="⏭ Pas geç", callback_data=f"uno:pass:{room_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _telegram_id(user_id: int) -> int | None:
    async with SessionLocal() as db:
        return await db.scalar(select(User.telegram_user_id).where(User.id == user_id))


async def _send_turn(bot, room_id: int, state: dict) -> None:
    player_id = current_player(state)
    telegram_id = await _telegram_id(player_id)
    if telegram_id is None:
        return
    try:
        await bot.send_message(
            telegram_id,
            "🎴 *UNO sırası sende!* Kartlarından birini seç veya kart çek.",
            reply_markup=_hand_keyboard(room_id, state, player_id),
        )
    except Exception:
        chat_id = state.get("chat_id")
        if chat_id:
            await bot.send_message(chat_id, "⚠️ Sıradaki oyuncu önce bota özelden /start göndermeli; kartları özelden iletemiyorum.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🤖 Puffin Game Box'ı aç", url="https://t.me/PuffinGameBot?start=uno")]]))


async def _publish(bot, room, state: dict, note: str = "") -> None:
    players = state["players"]
    counts = [f"👤 Oyuncu {i + 1}: {len(state['hands'][str(pid)])} kart" for i, pid in enumerate(players)]
    top = state["discard_pile"][-1]
    turn_no = state["turn"] + 1
    text = (
        "🐧 *PUFFIN UNO*\n"
        f"Üst kart: {_card_label(top)}\n"
        f"Seçili renk: {_COLOR[state['chosen_color']]}\n"
        f"Sıra: Oyuncu {turn_no}\n"
        + "\n".join(counts)
        + (f"\n\n{note}" if note else "")
    )
    try:
        await bot.edit_message_text(
            text, chat_id=room.chat_id, message_id=state["group_message_id"],
            reply_markup=None,
        )
    except Exception:
        await bot.send_message(room.chat_id, text)


async def _persist_and_advance(callback: CallbackQuery, room_id: int, state: dict, note: str) -> None:
    room = await get_room_by_id(room_id)
    if room is None:
        await callback.answer("Oda bulunamadı.", show_alert=True)
        return
    if callback.message is not None:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
    if state["status"] == "finished":
        await finish_room(room_id, state)
        for player_id in state["players"]:
            await record_game_result(player_id, "uno", "win" if player_id == state["winner"] else "loss")
        winner_tg = await _telegram_id(state["winner"])
        winner_label = f"tg:{winner_tg}" if winner_tg else "Oyuncu"
        await callback.bot.send_message(room.chat_id, f"🏆 UNO bitti! Kazanan: {winner_label}")
        await callback.answer("Oyunu kazandın!")
        return
    await update_room_state(room_id, state)
    room = await get_room_by_id(room_id)
    await _publish(callback.bot, room, state, note)
    await _send_turn(callback.bot, room_id, state)
    await callback.answer("Hamle kaydedildi.")


@router.callback_query(F.data.startswith("uno:play:"))
async def uno_play(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    _, _, room_id_s, index_s = callback.data.split(":")
    room_id, index = int(room_id_s), int(index_s)
    user = await upsert_user(callback.from_user)
    room = await get_room_by_id(room_id)
    if room is None or room.status.value != "active" or room.game_code != "uno":
        await callback.answer("Aktif UNO odası bulunamadı.", show_alert=True)
        return
    state = room.state or {}
    if current_player(state) != user.id:
        await callback.answer("Şu anda sıra sende değil.", show_alert=True)
        return
    hand = state["hands"][str(user.id)]
    if not 0 <= index < len(hand):
        await callback.answer("Kart artık elinde değil.", show_alert=True)
        return
    card = hand[index]
    if card["color"] == "wild":
        colors = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=_COLOR[color], callback_data=f"uno:color:{room_id}:{index}:{color}")
            for color in ("red", "yellow", "green", "blue")
        ]])
        await callback.message.answer("🌈 Hangi rengi seçiyorsun?", reply_markup=colors)
        await callback.answer()
        return
    try:
        play_card(state, user.id, index)
    except ValueError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    await _persist_and_advance(callback, room_id, state, f"{callback.from_user.full_name} kart oynadı.")


@router.callback_query(F.data.startswith("uno:color:"))
async def uno_choose_color(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    _, _, room_id_s, index_s, color = callback.data.split(":")
    room_id, index = int(room_id_s), int(index_s)
    user = await upsert_user(callback.from_user)
    room = await get_room_by_id(room_id)
    if room is None or room.status.value != "active":
        await callback.answer("Oyun bulunamadı.", show_alert=True)
        return
    state = room.state or {}
    if current_player(state) != user.id:
        await callback.answer("Şu anda sıra sende değil.", show_alert=True)
        return
    try:
        play_card(state, user.id, index, chosen_color=color)
    except ValueError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    await _persist_and_advance(callback, room_id, state, f"Renk seçildi: {_COLOR[color]}")


@router.callback_query(F.data.startswith("uno:draw:"))
async def uno_draw(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    room_id = int(callback.data.rsplit(":", 1)[-1])
    user = await upsert_user(callback.from_user)
    room = await get_room_by_id(room_id)
    if room is None or room.status.value != "active":
        await callback.answer("Oyun bulunamadı.", show_alert=True)
        return
    state = room.state or {}
    if current_player(state) != user.id:
        await callback.answer("Şu anda sıra sende değil.", show_alert=True)
        return
    try:
        card = draw_card(state, user.id)
    except ValueError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    if not card:
        pass_turn(state, user.id)
        await _persist_and_advance(callback, room_id, state, "Çekme destesi tükendi; sıra diğer oyuncuya geçti.")
        return
    await update_room_state(room_id, state)
    await _publish(callback.bot, room, state, "Kart çekildi. Oynayabilir veya pas geçebilirsin.")
    await callback.message.edit_text(
        f"🃏 Çektiğin kart: {_card_label(card)}\nOynanabilir kartın varsa seç, yoksa pas geç.",
        reply_markup=_hand_keyboard(room_id, state, user.id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("uno:pass:"))
async def uno_pass(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    room_id = int(callback.data.rsplit(":", 1)[-1])
    user = await upsert_user(callback.from_user)
    room = await get_room_by_id(room_id)
    if room is None or room.status.value != "active":
        await callback.answer("Oyun bulunamadı.", show_alert=True)
        return
    state = room.state or {}
    try:
        pass_turn(state, user.id)
    except ValueError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    await _persist_and_advance(callback, room_id, state, "Oyuncu pas geçti.")


async def launch_uno_room(bot, room, state: dict, message_id: int) -> None:
    state["chat_id"] = room.chat_id
    state["group_message_id"] = message_id
    await update_room_state(room.id, state)
    await _publish(bot, room, state, "Kartların özel mesajına gönderilecek. Bota /start göndermiş olmalısın.")
    await _send_turn(bot, room.id, state)
