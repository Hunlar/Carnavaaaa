from aiogram import F, Router
from aiogram.dispatcher.event.bases import SkipHandler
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
    if state.get("status") == "active" and not state.get("explainer_user_id"):
        b.button(text=lang["tabu-explain"], callback_data=f"tabu:explain:{session_id}")
    elif state.get("status") == "active":
        b.button(text=lang["tabu-pass"], callback_data=f"tabu:pass:{session_id}")
    else:
        b.button(text=lang["tabu-waiting"], callback_data="tabu:noop")
    b.adjust(1)
    return b.as_markup()


def _card_keyboard(lang: dict, session_id: int):
    b = InlineKeyboardBuilder()
    b.button(text=lang["tabu-correct"], callback_data=f"tabu:correct:{session_id}")
    b.button(text=lang["tabu-pass"], callback_data=f"tabu:pass:{session_id}")
    b.adjust(2)
    return b.as_markup()


def _render_group(lang: dict, state: dict) -> str:
    scores = state.get("scores", [0, 0])
    score_line = f"{lang['tabu-team1']}: {scores[0]}  |  {lang['tabu-team2']}: {scores[1]}"
    if state.get("status") == "finished":
        winner = lang["tabu-draw"] if scores[0] == scores[1] else lang["tabu-team1"] if scores[0] > scores[1] else lang["tabu-team2"]
        return f"{lang['tabu-finished']}\n\n{score_line}\n{lang['tabu-winner']}: {winner}"
    team = lang["tabu-team1"] if state.get("turn", 0) == 0 else lang["tabu-team2"]
    status = lang["tabu-waiting"] if state.get("explainer_user_id") else lang["tabu-choose-explainer"]
    return (f"{lang['icon-tabu']} *{lang['game-tabu']}*\n"
            f"{lang['tabu-card']} {state['index'] + 1}/{len(state['deck'])}\n"
            f"{score_line}\n\n"
            f"{lang['tabu-turn']}: *{team}*\n"
            f"{status}")


def _render_private_card(lang: dict, state: dict) -> str:
    card = game.current_card(state)
    if card is None:
        return lang["tabu-finished"]
    word, forbidden = card
    forbidden_text = "\n".join(f"• {item}" for item in forbidden)
    text = f"🎯 Kelime: {word}\n\n{lang['tabu-forbidden']}:\n{forbidden_text}"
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
    language = (user.language_code or "en").split("-")[0]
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
    if session is None or session.game_code != "tabu" or session.status.value != "active":
        await callback.answer(lang["tabu-expired"], show_alert=True)
        return
    if callback.message.chat.id != session.telegram_chat_id:
        await callback.answer(lang["tabu-expired"], show_alert=True)
        return
    state = dict(session.state or {})
    if state.get("explainer_user_id"):
        await callback.answer(lang["tabu-waiting"], show_alert=True)
        return
    state["explainer_user_id"] = user.id
    state["group_message_id"] = callback.message.message_id
    await update_session_state(session_id, state, None)
    await callback.message.edit_text(
        _render_group(lang, state),
        reply_markup=_group_keyboard(lang, session_id, state),
    )
    # Telegram displays this alert only to the player who tapped the button.
    await callback.answer(_render_private_card(lang, state), show_alert=True)


@router.callback_query(F.data.startswith("tabu:correct:") | F.data.startswith("tabu:pass:"))
async def tabu_action(callback: CallbackQuery) -> None:
    if callback.message is None or callback.from_user is None:
        return
    try:
        action, session_id = callback.data.split(":")[1:]
        session_id = int(session_id)
    except (ValueError, IndexError):
        await callback.answer()
        return
    user = await upsert_user(callback.from_user)
    lang = get_language_pack(user.language_code)
    session = await get_session_by_id(session_id)
    if session is None or session.game_code != "tabu" or session.status.value != "active":
        await callback.answer(lang["tabu-expired"], show_alert=True)
        return
    state = dict(session.state or {})
    if state.get("explainer_user_id") != user.id:
        await callback.answer(lang["tabu-not-explainer"], show_alert=True)
        return
    if not game.advance(state, action == "correct"):
        await callback.answer(lang["tabu-expired"], show_alert=True)
        return
    state.pop("explainer_user_id", None)
    group_message_id = state.get("group_message_id")
    await update_session_state(session_id, state, None)
    if state["status"] == "finished":
        await finish_session(session_id, state, None)
        result = "draw" if state["scores"][0] == state["scores"][1] else ("win" if state["scores"][0] > state["scores"][1] else "loss")
        await record_game_result(session.created_by_user_id, "tabu", result)
    try:
        await callback.bot.edit_message_text(
            chat_id=session.telegram_chat_id,
            message_id=group_message_id,
            text=_render_group(lang, state),
            reply_markup=_group_keyboard(lang, session_id, state),
        )
    except Exception:
        pass
    await callback.answer(lang["tabu-saved"])


@router.message(F.text)
async def tabu_group_answer(message: Message) -> None:
    """Accept Tabu guesses directly in the group chat."""
    if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP) or message.from_user is None:
        raise SkipHandler
    guess = (message.text or "").strip()
    if not guess or guess.startswith("/") or len(guess) > 80:
        raise SkipHandler
    from app.services.sessions import get_active_chat_session
    session = await get_active_chat_session(message.chat.id, "tabu")
    if session is None:
        raise SkipHandler
    state = dict(session.state or {})
    if state.get("status") != "active" or not state.get("explainer_user_id"):
        raise SkipHandler
    user = await upsert_user(message.from_user)
    if user.id == state.get("explainer_user_id"):
        raise SkipHandler
    card = game.current_card(state)
    if card is None:
        raise SkipHandler
    target = card[0].strip().casefold()
    answer = guess.strip(" .,!?:;").casefold()
    if answer != target:
        raise SkipHandler
    winner_name = message.from_user.full_name
    if not game.advance(state, True):
        raise SkipHandler
    state.pop("explainer_user_id", None)
    group_message_id = state.get("group_message_id")
    await update_session_state(session.id, state, None)
    if state["status"] == "finished":
        await finish_session(session.id, state, None)
        result = ("draw" if state["scores"][0] == state["scores"][1]
                  else "win" if state["scores"][0] > state["scores"][1] else "loss")
        await record_game_result(session.created_by_user_id, "tabu", result)
    lang = get_language_pack(user.language_code)
    # Announce the first correct answer as a new message in the group chat.
    # Tabu never sends a private message; all players see the result here.
    await message.answer(
        f"🎉 {winner_name} doğru kelimeyi buldu: {card[0]}",
    )
    try:
        await message.bot.edit_message_text(
            chat_id=session.telegram_chat_id,
            message_id=group_message_id,
            text=_render_group(lang, state),
            reply_markup=_group_keyboard(lang, session.id, state),
        )
    except Exception:
        # The public announcement above is already delivered; keep the game moving.
        pass


@router.callback_query(F.data == "tabu:noop")
async def tabu_noop(callback: CallbackQuery) -> None:
    await callback.answer()
