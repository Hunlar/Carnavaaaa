"""Group quiz UI with one answer per player and owner-controlled next question."""
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.games.quiz.game import answer_question, current_question, next_question
from app.services.rooms import finish_room, get_room, get_room_by_id, update_room_state
from app.services.sessions import record_game_result
from app.services.users import upsert_user

router = Router(name="quiz")


def _keyboard(room_id: int, state: dict) -> InlineKeyboardMarkup:
    question = current_question(state)
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{'🅰️' if i == 0 else '🅱️' if i == 1 else '🅲' if i == 2 else '🅳'} {option}",
                              callback_data=f"quiz:answer:{room_id}:{i}")]
        for i, option in enumerate(question["options"])
    ])


def _text(state: dict) -> str:
    q = current_question(state) if state["status"] == "active" else None
    score_lines = [f"• Oyuncu {i + 1}: {state['scores'][str(pid)]} puan"
                   for i, pid in enumerate(state["players"])]
    if q is None:
        return "🧠 *PUFFIN QUIZ*\nQuiz tamamlandı.\n" + "\n".join(score_lines)
    return (
        "🧠 *PUFFIN QUIZ*\n"
        f"Soru {q['number']}/{q['total']}\n\n"
        f"*{q['question']}*\n\n"
        f"Cevaplayan: {len(state['answered'])}/{len(state['players'])}\n"
        + "\n".join(score_lines)
    )


async def launch_quiz(bot, room, state: dict, message_id: int) -> None:
    state["chat_id"] = room.chat_id
    state["group_message_id"] = message_id
    await update_room_state(room.id, state)
    await bot.edit_message_text(
        _text(state), chat_id=room.chat_id, message_id=message_id,
        reply_markup=_keyboard(room.id, state),
    )


async def _finish_quiz(bot, room_id: int, room, state: dict) -> None:
    await finish_room(room_id, state)
    for player_id in state["players"]:
        if state["winner"] is None:
            result = "draw"
        else:
            result = "win" if player_id == state["winner"] else "loss"
        await record_game_result(player_id, "quiz", result)
    await bot.edit_message_text(
        _text(state) + ("\n\n🤝 Berabere!" if state["winner"] is None else "\n\n🏆 Quiz şampiyonu belli oldu!"),
        chat_id=room.chat_id, message_id=state["group_message_id"], reply_markup=None,
    )


async def _advance(bot, room_id: int, room, state: dict) -> None:
    next_question(state)
    if state["status"] == "finished":
        await _finish_quiz(bot, room_id, room, state)
    else:
        await update_room_state(room_id, state)
        await bot.edit_message_text(
            _text(state), chat_id=room.chat_id, message_id=state["group_message_id"],
            reply_markup=_keyboard(room_id, state),
        )


@router.callback_query(F.data.startswith("quiz:answer:"))
async def quiz_answer(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    _, _, room_id_s, option_s = callback.data.split(":")
    room_id, option_index = int(room_id_s), int(option_s)
    user = await upsert_user(callback.from_user)
    room = await get_room_by_id(room_id)
    if room is None or room.game_code != "quiz" or room.status.value != "active":
        await callback.answer("Aktif quiz bulunamadı.", show_alert=True)
        return
    state = room.state or {}
    try:
        correct = answer_question(state, user.id, option_index)
    except ValueError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    if len(state["answered"]) == len(state["players"]):
        await _advance(callback.bot, room_id, room, state)
    else:
        await update_room_state(room_id, state)
        await callback.bot.edit_message_text(
            _text(state), chat_id=room.chat_id, message_id=state["group_message_id"],
            reply_markup=_keyboard(room_id, state),
        )
    await callback.answer("Doğru! +1 puan" if correct else "Yanlış cevap.")


@router.message(Command("quiznext"))
async def quiz_next_command(message: Message) -> None:
    if not message.from_user:
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Kullanım: /quiznext ODA_KODU")
        return
    room = await get_room(parts[1])
    if room is None or room.game_code != "quiz" or room.status.value != "active":
        await message.answer("Aktif quiz bulunamadı.")
        return
    user = await upsert_user(message.from_user)
    state = room.state or {}
    if user.id != state["owner_user_id"]:
        await message.answer("Bir sonraki soruya yalnızca oda sahibi geçebilir.")
        return
    await _advance(message.bot, room.id, room, state)
    await message.answer("Sonraki soruya geçildi.")
