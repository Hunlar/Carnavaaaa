from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.games.tabu import game
from app.handlers.filters import GameCallbackFilter
from app.handlers.common import get_game_keyboard
from app.i18n.translator import get_language_pack
from app.services.sessions import create_solo_session, finish_session, get_session_by_id, record_game_result, update_session_state
from app.services.users import upsert_user

router = Router()


def _menu_text(lang: dict) -> str:
    return f"{lang['icon-tabu']} *{lang['game-tabu']}*\n\n{lang['tabu-menu-desc']}"


def _group_keyboard(lang: dict, session_id: int, state: dict):
    b = InlineKeyboardBuilder()
    if state.get("status") == "active":
        if not state.get("explainer_user_id"):
            b.button(text="🎙️ Anlatıcı Ol / Kelimeyi Gör", callback_data=f"tabu:explain:{session_id}")
        else:
            b.button(text="⏭️ Pas Geç", callback_data=f"tabu:pass:{session_id}")
    b.adjust(1)
    return b.as_markup()


def _render_group(lang: dict, state: dict) -> str:
    scores = state.get("scores", [0, 0])
    score_line = f"{lang['tabu-team1']}: {scores[0]}  |  {lang['tabu-team2']}: {scores[1]}"
    if state.get("status") == "finished":
        winner = lang["tabu-draw"] if scores[0] == scores[1] else lang["tabu-team1"] if scores[0] > scores[1] else lang["tabu-team2"]
        return f"{lang['tabu-finished']}\n\n{score_line}\n{lang['tabu-winner']}: {winner}"
    team = lang["tabu-team1"] if state.get("turn", 0) == 0 else lang["tabu-team2"]
    explainer = state.get("explainer_name")
    status = f"🎙️ Anlatıcı: {explainer}\nCevapları bu gruba yazın!" if explainer else "Anlatıcı olmak için butona basın."
    card = game.current_card(state)
    target = card[0] if card else ""
    return (f"{lang['icon-tabu']} *{lang['game-tabu']}*\n"
            f"🎴 Kart: {state['index'] + 1}/{len(state['deck'])}\n"
            f"{score_line}\n\n"
            f"Sıra: *{team}*\n"
            f"{status}\n"
            f"🗣️ Doğru kelimeyi gruba yazın.")


def _render_card_alert(state: dict) -> str:
    card = game.current_card(state)
    if card is None:
        return "Oyun tamamlandı."
    word, forbidden = card
    text = f"🎯 Kelime: {word}\n\n🚫 Yasaklı kelimeler:\n" + "\n".join(f"• {item}" for item in forbidden)
    return text[:195]


async def open_tabu_menu(message: Message, user, lang: dict) -> None:
    await message.answer(_menu_text(lang), reply_markup=get_game_keyboard("tabu", lang, chat_type=message.chat.type))


@router.callback_query(GameCallbackFilter("bot", "tabu"))
async def tabu_private(callback: CallbackQuery, user, lang: dict) -> None:
    if callback.message:
        await callback.message.answer(lang["tabu-group-only"], reply_markup=get_game_keyboard("tabu", lang, chat_type=callback.message.chat.type))
    await callback.answer()


@router.callback_query(GameCallbackFilter("group", "tabu"))
async def tabu_start(callback: CallbackQuery, user, lang: dict) -> None:
    if callback.message is None:
        return
    if callback.message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        await callback.answer(lang["tabu-group-only"], show_alert=True)
        return
    language = (user.language_code or "tr").split("-")[0]
    state = game.new_game_state(language)
    session = await create_solo_session(user.id, callback.message.chat.id, "tabu", state)
    await callback.message.answer(_render_group(lang, state), reply_markup=_group_keyboard(lang, session.id, state))
    await callback.answer()


@router.callback_query(F.data.startswith("tabu:explain:"))
async def tabu_explain(callback: CallbackQuery) -> None:
    if callback.message is None or callback.from_user is None:
        return
    try:
        session_id = int(callback.data.rsplit(":", 1)[1])
    except (ValueError, IndexError):
        await callback.answer()
        return
    user = await upsert_user(callback.from_user)
    lang = get_language_pack(user.language_code)
    session = await get_session_by_id(session_id)
    if session is None or session.game_code != "tabu" or session.status.value != "active" or callback.message.chat.id != session.telegram_chat_id:
        await callback.answer(lang["tabu-expired"], show_alert=True)
        return
    state = dict(session.state or {})
    if state.get("explainer_user_id"):
        await callback.answer("Bu tur için anlatıcı zaten seçildi.", show_alert=True)
        return
    state["explainer_user_id"] = callback.from_user.id
    state["explainer_name"] = callback.from_user.full_name
    state["group_message_id"] = callback.message.message_id
    await update_session_state(session_id, state, None)
    # Telegram callback alerts are visible only to the user who pressed the button.
    await callback.answer(_render_card_alert(state), show_alert=True)
    await callback.message.edit_text(_render_group(lang, state), reply_markup=_group_keyboard(lang, session_id, state))


async def _advance_tabu(bot, session, state: dict, lang: dict, winner_name: str | None = None) -> None:
    explainer_id = state.get("explainer_user_id")
    if winner_name:
        # The current team receives a point for the first correct group-chat answer.
        state["scores"][state.get("turn", 0)] += 1
        state["correct"] = state.get("correct", 0) + 1
    else:
        state["passes"] = state.get("passes", 0) + 1
    state["index"] += 1
    state["turn"] = 1 - state.get("turn", 0)
    state.pop("explainer_user_id", None)
    state.pop("explainer_name", None)
    if state["index"] >= len(state.get("deck", [])):
        state["status"] = "finished"
    await update_session_state(session.id, state, None)
    if state["status"] == "finished":
        await finish_session(session.id, state, None)
        result = "draw" if state["scores"][0] == state["scores"][1] else ("win" if state["scores"][0] > state["scores"][1] else "loss")
        await record_game_result(session.created_by_user_id, "tabu", result)
    text = (f"✅ Doğru cevap: {winner_name}\n" if winner_name else "⏭️ Kart pas geçildi.\n") + _render_group(lang, state)
    try:
        await bot.edit_message_text(chat_id=session.telegram_chat_id, message_id=state.get("group_message_id", 0), text=text, reply_markup=_group_keyboard(lang, session.id, state))
    except Exception:
        await bot.send_message(session.telegram_chat_id, text, reply_markup=_group_keyboard(lang, session.id, state))


@router.callback_query(F.data.startswith("tabu:pass:"))
async def tabu_pass(callback: CallbackQuery) -> None:
    if callback.message is None or callback.from_user is None:
        return
    session_id = int(callback.data.rsplit(":", 1)[1])
    session = await get_session_by_id(session_id)
    if session is None or session.game_code != "tabu" or session.status.value != "active":
        await callback.answer("Bu oyun artık aktif değil.", show_alert=True)
        return
    state = dict(session.state or {})
    if state.get("explainer_user_id") != callback.from_user.id:
        await callback.answer("Bu işlemi yalnızca anlatıcı yapabilir.", show_alert=True)
        return
    await callback.answer("Kart geçildi.")
    await _advance_tabu(callback.bot, session, state, get_language_pack(callback.from_user.language_code))


@router.message(F.text)
async def tabu_group_answer(message: Message) -> None:
    if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP) or message.from_user is None:
        return
    # Ignore commands and messages outside an active Tabu round.
    guess = (message.text or "").strip()
    if not guess or guess.startswith("/") or len(guess) > 80:
        return
    from app.services.sessions import get_active_chat_session
    session = await get_active_chat_session(message.chat.id, "tabu")
    if session is None:
        from app.handlers.wordhunt import wordhunt_group_message
        await wordhunt_group_message(message)
        return
    state = dict(session.state or {})
    if state.get("status") != "active" or not state.get("explainer_user_id") or message.from_user.id == state.get("explainer_user_id"):
        return
    card = game.current_card(state)
    if card is None or guess.casefold().strip(" .!?") != card[0].casefold():
        return
    await upsert_user(message.from_user)
    await _advance_tabu(message.bot, session, state, get_language_pack(message.from_user.language_code), message.from_user.full_name)


@router.callback_query(F.data == "tabu:noop")
async def tabu_noop(callback: CallbackQuery) -> None:
    await callback.answer()
