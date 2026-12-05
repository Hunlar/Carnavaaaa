from __future__ import annotations

import asyncio
import json
import random
import unicodedata
from collections import Counter
from pathlib import Path

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.services.sessions import (
    create_solo_session, finish_session, get_active_chat_session,
    get_session_by_id, update_session_state,
)
from app.services.users import upsert_user

router = Router()
_WORDS_PATH = Path(__file__).resolve().parents[1] / "i18n" / "words.json"
_RAW_WORDS = json.loads(_WORDS_PATH.read_text(encoding="utf-8"))
_TR_WORDS = {w.casefold() for w in _RAW_WORDS.get("tr", []) if len(w) >= 3}\n_TR_WORDS.update("abi ada ağı akıl al anı ara arı art aşk ata avı ayı bal baş bel ben bez bin bir bit bol boş boy buz can cep çay çek çil çok dal dar dem den dil din diş diz don dört duy düz düş eğe el elb en em er ev evi geç gel gen göz gün hak hal ham han har has hat hay hem hep her hiç hoş iç içe iki ilk in ip iri ise iş it kaç kal kan kap kar kas kat kay kaz kek kel kem kes ket kez kır kız kol kon kor koş koy kök kül kur kuş kut laf lak mal mat mey mil mor muz nal nar naz nem net oda odun ok ol on or ot ova oy öz pak pas pay pek pil pir pis pot pul pus raf rah ram rap ray ret rol rom ruh saç sağ sak sal san sar sat sav say sel sen ses set sev sığ sır sis sol son soy söz suç süt şal şan şat şiş tak tam tan taş tat tek tel ten ter tez tık tıp tok ton top toz tur tut tuz uç üç ufak uğur un ur us ut uz var ver yol yor yük yüz".split())
_TASKS: dict[int, asyncio.Task] = {}
_LOCKS: dict[int, asyncio.Lock] = {}


def _norm(value: str) -> str:
    return unicodedata.normalize("NFC", value.strip().translate(str.maketrans({"İ": "i", "I": "ı"})).casefold())


def _can_form(word: str, target: str) -> bool:
    available = Counter(_norm(target))
    needed = Counter(_norm(word))
    return all(count <= available[ch] for ch, count in needed.items())


def _pick_target() -> str:
    candidates = [w for w in _RAW_WORDS.get("tr", []) if 5 <= len(w) <= 8]
    random.shuffle(candidates)
    for target in candidates:
        if sum(1 for w in _TR_WORDS if 3 <= len(w) < len(target) and _can_form(w, target) and _norm(w) != _norm(target)) >= 4:
            return target.upper()
    return "OYUNCAK"


def _round_text(state: dict) -> str:
    return (
        "🎮 *APEX | KELİME AVI*\n\n"
        f"🔤 Ana kelime: *{state['target']}*\n"
        f"🔄 Tur: *{state['round']}/{state['total_rounds']}*\n"
        "⏱️ Süre: *60 saniye*\n\n"
        "Ana kelimenin harfleriyle en az 3 harfli Türkçe kelimeler yazın. "
        "Her harfi, ana kelimede bulunduğu sayıdan fazla kullanamazsınız.\n"
        "Her doğru ve benzersiz kelime +1 puan kazandırır."
    )


def _score_text(state: dict) -> str:
    scores = sorted(state.get("scores", {}).items(), key=lambda item: item[1].get("points", 0), reverse=True)
    if not scores:
        return "Henüz kimse puan kazanamadı."
    return "\n".join(
        f"{i}. {entry.get('name', 'Oyuncu')}: {entry.get('points', 0)} puan"
        for i, (_, entry) in enumerate(scores, 1)
    )


def _round_keyboard(total: int):
    b = InlineKeyboardBuilder()
    for count in (5, 10, 15):
        b.button(text=f"{count} Tur", callback_data=f"wordhunt:start:{count}")
    b.adjust(3)
    return b.as_markup()


async def _finish(bot, session, state: dict, reason: str) -> None:
    state["status"] = "finished"
    await finish_session(session.id, state, None)
    text = (
        "🏁 *APEX | KELİME AVI SONA ERDİ*\n\n"
        f"{reason}\n\n🏆 *Puan Tablosu*\n{_score_text(state)}"
    )
    await bot.send_message(session.telegram_chat_id, text)


async def _round_clock(bot, session_id: int) -> None:
    try:
        while True:
            await asyncio.sleep(60)
            session = await get_session_by_id(session_id)
            if session is None or session.status.value != "active" or session.game_code != "wordhunt":
                return
            state = dict(session.state or {})
            if state.get("status") != "active":
                return
            if state.get("round_messages", 0) == 0:
                state["idle_rounds"] = state.get("idle_rounds", 0) + 1
            else:
                state["idle_rounds"] = 0
            if state["idle_rounds"] >= 2:
                await _finish(bot, session, state, "Arka arkaya iki tur oyuncu mesajı gelmedi.")
                return
            if state["round"] >= state["total_rounds"]:
                await _finish(bot, session, state, "Seçilen tur sayısı tamamlandı.")
                return
            state["round"] += 1
            state["target"] = _pick_target()
            state["round_messages"] = 0
            state["round_words"] = []
            await update_session_state(session_id, state, None)
            await bot.send_message(session.telegram_chat_id, _round_text(state))
    except asyncio.CancelledError:
        raise
    finally:
        _TASKS.pop(session_id, None)


@router.callback_query(F.data == "wordhunt:menu")
async def wordhunt_menu(callback: CallbackQuery) -> None:
    if callback.message is None or callback.message.chat.type not in ("group", "supergroup"):
        await callback.answer("Kelime Avı grup sohbetlerinde oynanır.", show_alert=True)
        return
    await callback.message.answer(
        "🎮 *APEX | KELİME AVI*\n\n❓ Nasıl oynanır?\nBot bir ana kelime verir. Bu kelimenin harfleriyle en az 3 harfli yeni Türkçe kelimeler yazın. Bir harfi, ana kelimede bulunduğu sayıdan fazla kullanamazsınız.\n\n⛔ Ana kelimenin kendisi ve daha önce bulunan kelimeler puan kazandırmaz.\n⏱️ Her tur 60 saniyedir. Her doğru kelime +1 puan kazandırır; puanlar yalnızca sonuçta gösterilir.\n🏁 Arka arkaya iki tur oyuncu mesajı gelmezse oyun sona erer.\n\nBaşlangıç tur sayısını seçin:",
        reply_markup=_round_keyboard(5),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("wordhunt:start:"))
async def wordhunt_start(callback: CallbackQuery) -> None:
    if callback.message is None or callback.from_user is None:
        return
    if callback.message.chat.type not in ("group", "supergroup"):
        await callback.answer("Bu oyun grup sohbetlerinde oynanır.", show_alert=True)
        return
    try:
        total = int(callback.data.rsplit(":", 1)[1])
    except (TypeError, ValueError):
        await callback.answer()
        return
    if total not in (5, 10, 15):
        await callback.answer("Geçersiz tur sayısı.", show_alert=True)
        return
    user = await upsert_user(callback.from_user)
    state = {
        "status": "active", "target": _pick_target(), "round": 1,
        "total_rounds": total, "round_messages": 0, "round_words": [],
        "idle_rounds": 0, "scores": {},
    }
    session = await create_solo_session(user.id, callback.message.chat.id, "wordhunt", state)
    await callback.message.answer(_round_text(state))
    task = _TASKS.pop(session.id, None)
    if task:
        task.cancel()
    _TASKS[session.id] = asyncio.create_task(_round_clock(callback.bot, session.id))
    await callback.answer("Kelime Avı başladı!")


async def wordhunt_group_message(message: Message) -> None:
    if message.chat.type not in ("group", "supergroup") or message.from_user is None:
        return
    text = (message.text or "").strip()
    if not text or text.startswith("/") or len(text) > 40:
        return
    session = await get_active_chat_session(message.chat.id, "wordhunt")
    if session is None:
        return
    lock = _LOCKS.setdefault(session.id, asyncio.Lock())
    async with lock:
        session = await get_session_by_id(session.id)
        if session is None or session.status.value != "active":
            return
        state = dict(session.state or {})
        if state.get("status") != "active":
            return
        state["round_messages"] = state.get("round_messages", 0) + 1
        guess = _norm(text)
        target = state["target"]
        seen = set(state.get("round_words", []))
        valid = (
            len(guess) >= 3 and guess in _TR_WORDS
            and guess != _norm(target) and guess not in seen
            and _can_form(guess, target)
        )
        if valid:
            seen.add(guess)
            state["round_words"] = list(seen)
            entry = state.setdefault("scores", {}).setdefault(
                str(message.from_user.id),
                {"name": message.from_user.full_name, "points": 0},
            )
            entry["name"] = message.from_user.full_name
            entry["points"] = entry.get("points", 0) + 1
            await update_session_state(session.id, state, None)
            # Puanlar yalnızca oyun sonunda açıklanır.
        else:
            await update_session_state(session.id, state, None)
