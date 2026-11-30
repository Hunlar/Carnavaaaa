import random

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
    return f"{lang['icon-tabu']} *{lang['game-tabu']}*\\n\\n{lang['tabu-menu-desc']}"


def _keyboard(lang: dict, session_id: int, state: dict):
    b = InlineKeyboardBuilder()
    card = game.current_card(state)
    if card is not None:
        b.button(text=lang['tabu-correct'], callback_data=f"tabu:correct:{session_id}")
        b.button(text=lang['tabu-pass'], callback_data=f"tabu:pass:{session_id}")
        b.adjust(2)
    else:
        b.button(text=lang['main-back'], callback_data="main:back")
    return b.as_markup()


def _render(lang: dict, state: dict, session_id: int) -> str:
    card = game.current_card(state)
    scores = state.get('scores', [0, 0])
    score_line = f"{lang['tabu-team1']}: {scores[0]}  |  {lang['tabu-team2']}: {scores[1]}"
    if card is None:
        winner = lang['tabu-draw'] if scores[0] == scores[1] else lang['tabu-team1'] if scores[0] > scores[1] else lang['tabu-team2']
        return f"{lang['tabu-finished']}\\n\\n{score_line}\\n{lang['tabu-winner']}: {winner}"
    word, forbidden = card
    team = lang['tabu-team1'] if state.get('turn', 0) == 0 else lang['tabu-team2']
    forbidden_text = "\\n".join(f"• {item}" for item in forbidden)
    return (f"{lang['icon-tabu']} *{lang['game-tabu']}*\\n"
            f"{lang['tabu-card']} {state['index'] + 1}/{len(state['deck'])}\\n"
            f"{score_line}\\n\\n"
            f"{lang['tabu-turn']}: *{team}*\\n\\n"
            f"🎯 *{word}*\\n\\n"
            f"{lang['tabu-forbidden']}:\\n{forbidden_text}\\n\\n"
            f"{lang['tabu-instruction']}")


async def open_tabu_menu(message: Message, user, lang: dict) -> None:
    await message.answer(_menu_text(lang), reply_markup=get_game_keyboard("tabu", lang, chat_type=message.chat.type))


@router.callback_query(GameCallbackFilter("bot", "tabu"))
async def tabu_private(callback: CallbackQuery) -> None:
    if callback.message:
        user = await upsert_user(callback.from_user)
        lang = get_language_pack(user.language_code)
        await callback.message.answer(lang['tabu-group-only'], reply_markup=get_game_keyboard("tabu", lang, chat_type=callback.message.chat.type))
    await callback.answer()


@router.callback_query(GameCallbackFilter("group", "tabu"))
async def tabu_start(callback: CallbackQuery) -> None:
    if callback.message is None:
        return
    user = await upsert_user(callback.from_user)
    lang = get_language_pack(user.language_code)
    if callback.message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        await callback.answer(lang['tabu-group-only'], show_alert=True)
        return
    state = game.new_game_state(user.language_code.split('-')[0] if user.language_code else 'en')
    session = await create_solo_session(user.id, callback.message.chat.id, "tabu", state)
    await callback.message.answer(_render(lang, state, session.id), reply_markup=_keyboard(lang, session.id, state))
    await callback.answer()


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
        await callback.answer(lang['tabu-expired'], show_alert=True)
        return
    if callback.message.chat.id != session.telegram_chat_id:
        await callback.answer(lang['tabu-expired'], show_alert=True)
        return
    state = dict(session.state or {})
    if not game.advance(state, action == "correct"):
        await callback.answer(lang['tabu-expired'], show_alert=True)
        return
    await update_session_state(session_id, state, None)
    if state['status'] == 'finished':
        await finish_session(session_id, state, None)
        await record_game_result(session.created_by_user_id, "tabu", "draw" if state['scores'][0] == state['scores'][1] else ("win" if state['scores'][0] > state['scores'][1] else "loss"))
    await callback.message.edit_text(_render(lang, state, session_id), reply_markup=_keyboard(lang, session_id, state))
    await callback.answer(lang['tabu-saved'])
