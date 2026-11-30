"""Community commands for Puffin Game Box (AI provider is intentionally optional)."""
from __future__ import annotations

import random
from html import escape

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.types import BotCommand, Message
from sqlalchemy import select

from app.db.models import GameSession, SessionMode, SessionStatus
from app.db.session import SessionLocal
from app.handlers.common import GAMES, START_BANNER_URL, cmd_start
from app.i18n.translator import get_language_pack
from app.services.sessions import get_global_leaderboard, format_leaderboard_text
from app.services.users import upsert_user

router = Router(name="community_commands")

QUOTES = [
    "Bazen en büyük zafer, vazgeçmemeyi seçmektir.",
    "Küçük adımlar da seni ileri götürür.",
    "Kendine inan; başlamanın yarısı cesarettir.",
    "Dün dünde kaldı. Bugün yeni bir fırsat.",
    "Güzel şeyler, sabırla büyür.",
]
MOTIVATION = [
    "Bugün kendin için küçük de olsa güzel bir şey yap. 💪",
    "Yol uzun olabilir ama her adım seni hedefine yaklaştırır. 🔥",
    "Düşsen de kalk. Hikâyen henüz bitmedi. 🌟",
    "Kendine verdiğin sözü tut: devam et! 🚀",
]
POEMS = [
    "Bir umut düşer geceye,\nYıldız olur sessizce.\nYarın doğar yeniden,\nGüç bulur insan içinde.",
    "Rüzgâr eser, yol uzar,\nSabır kalpte iz yazar.\nHer yeni gün bir başlangıç,\nGüzel günler sana koşar.",
    "Gecenin ardı aydınlık,\nKalpte saklı bir sıcaklık.\nBir adım at, yeter bugün,\nYolunu bulur artık gönül.",
]
TRUTH = [
    "Şimdiye kadar sakladığın en komik sır ne?",
    "Grupta ilk tanışmak istediğin kişi kim?",
    "En son kime, neden yalan söyledin?",
    "Hayatında verdiğin en spontane karar neydi?",
    "Kendinde değiştirmek istediğin bir özellik ne?",
]
DARE = [
    "Son kullandığın emojiyi gruba gönder. 😄",
    "Bir sonraki mesajını sadece emojilerle yaz.",
    "Gruptan birine içten bir iltifat et. 💛",
    "10 saniyede sevdiğin bir şarkının sözünü yaz.",
    "Kendini üç kelimeyle anlat.",
]


def _lang(message: Message):
    return get_language_pack(message.from_user.language_code if message.from_user else "tr")


@router.message(Command("baslat", "basla"))
async def start_alias(message: Message) -> None:
    await cmd_start(message)


@router.message(Command("rehber"))
async def guide_command(message: Message) -> None:
    await help_command(message)


@router.message(Command("siir"))
async def poem_command(message: Message) -> None:
    await message.answer("✍️ " + random.choice(POEMS))


@router.message(Command("soz"))
async def quote_command(message: Message) -> None:
    await message.answer("💬 " + random.choice(QUOTES))


@router.message(Command("motivasyon"))
async def motivation_command(message: Message) -> None:
    await message.answer("🔥 " + random.choice(MOTIVATION))


@router.message(Command("d"))
async def truth_command(message: Message) -> None:
    await message.answer("✅ **DOĞRULUK**\n" + random.choice(TRUTH), parse_mode="Markdown")


@router.message(Command("c"))
async def dare_command(message: Message) -> None:
    await message.answer("🗡 **CESARET**\n" + random.choice(DARE), parse_mode="Markdown")


@router.message(Command("sizce"))
async def opinion_command(message: Message, command: CommandObject) -> None:
    question = (command.args or "").strip()
    if not question:
        await message.answer("Kullanım: /sizce Sence en iyi oyun hangisi?")
        return
    await message.bot.send_poll(
        chat_id=message.chat.id,
        question=question[:300],
        options=["Kesinlikle evet 👍", "Hayır 👎", "Kararsızım 🤔"],
        is_anonymous=False,
    )


@router.message(Command("cagir"))
async def invite_command(message: Message) -> None:
    if message.reply_to_message and message.reply_to_message.from_user:
        target = message.reply_to_message.from_user
        mention = f'<a href="tg://user?id={target.id}">{escape(target.full_name or "Oyuncu")}</a>'
        await message.answer(f"🎮 {mention}, oyuna davetlisin! /start yazıp Puffin Game Box'ı aç.", parse_mode="HTML")
        return
    if message.from_user:
        mention = f'<a href="tg://user?id={message.from_user.id}">{escape(message.from_user.full_name)}</a>'
        await message.answer(f"🎮 {mention} seni bir oyuna davet ediyor! Bir oyun seçip katıl.", parse_mode="HTML")
    else:
        await message.answer("Bir kullanıcı mesajına yanıt verip /cagir yaz.")


@router.message(Command("skorlar"))
async def scores_command(message: Message) -> None:
    if not message.from_user:
        return
    user = await upsert_user(message.from_user)
    lang = get_language_pack(user.language_code)
    entries, viewer = await get_global_leaderboard(viewer_user_id=user.id)
    await message.answer(format_leaderboard_text(entries, f"🏆 {lang['top-all-games']}", lang, viewer))


@router.message(Command("iptal"))
async def cancel_command(message: Message) -> None:
    if message.chat.type not in ("group", "supergroup"):
        await message.answer("ℹ️ İptal edilecek grup oyunu varsa grubun içinde /iptal kullan.")
        return
    async with SessionLocal() as session:
        result = await session.execute(
            select(GameSession).where(
                GameSession.telegram_chat_id == message.chat.id,
                GameSession.mode == SessionMode.group_match,
                GameSession.status.in_((SessionStatus.pending, SessionStatus.active)),
            )
        )
        matches = result.scalars().all()
        for match in matches:
            match.status = SessionStatus.abandoned
        if matches:
            await session.commit()
    await message.answer("🛑 Aktif grup oyunları iptal edildi." if matches else "Şu anda iptal edilecek aktif grup oyunu yok.")


@router.message(Command("resetskor"))
async def reset_scores_command(message: Message) -> None:
    if message.chat.type not in ("group", "supergroup") or not message.from_user:
        await message.answer("Bu komut yalnızca grup kurucusu tarafından grupta kullanılabilir.")
        return
    member = await message.bot.get_chat_member(message.chat.id, message.from_user.id)
    if member.status != "creator":
        await message.answer("⛔ Bu komutu yalnızca grubun kurucusu kullanabilir.")
        return
    # Scores are stored per user across all chats; clearing them here would erase
    # unrelated progress. We therefore only close this group's active matches.
    async with SessionLocal() as session:
        result = await session.execute(
            select(GameSession).where(
                GameSession.telegram_chat_id == message.chat.id,
                GameSession.mode == SessionMode.group_match,
                GameSession.status.in_((SessionStatus.pending, SessionStatus.active)),
            )
        )
        matches = result.scalars().all()
        for match in matches:
            match.status = SessionStatus.abandoned
        if matches:
            await session.commit()
    await message.answer(
        "⚠️ Bu botta skorlar gruba değil oyuncu hesaplarına bağlı tutuluyor. "
        "Başka gruplardaki ilerlemeyi silmemek için /resetskor yalnızca bu grubun açık oyunlarını kapattı."
    )


@router.message(Command("yapayzeka"))
async def ai_command(message: Message, command: CommandObject) -> None:
    if not (command.args or "").strip():
        await message.answer("🤖 Yapay zekâ sohbeti hazır olduğunda burada açılacak. Şimdilik kullanım: /yapayzeka Merhaba")
        return
    await message.answer("🤖 Yapay zekâ sağlayıcısını en son bağlayacağız. Bu özellik API anahtarı eklenince etkinleşecek.")


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    lang = _lang(message)
    lines = [
        f"<b>🐧 {lang['help-title']}</b>",
        f"/start — {lang['help-main-menu']}",
        f"/games — {lang['help-games-menu']}",
        f"/rehber — {lang['help-guide']}",
        f"/siir — {lang['help-poem']}",
        f"/soz — {lang['help-quote']}",
        f"/motivasyon — {lang['help-motivation']}",
        f"/yapayzeka — {lang['help-ai']}",
        f"/cagir — {lang['help-invite']}",
        f"/d — {lang['help-truth']}",
        f"/c — {lang['help-dare']}",
        f"/sizce Soru? — {lang['help-poll']}",
        f"/skorlar — {lang['help-scores']}",
        f"/iptal — {lang['help-cancel']}",
        f"/resetskor — {lang['help-reset']}",
        "",
        f"<b>{lang['help-game-commands']}</b>",
    ]
    for game in GAMES:
        for command in game.cmds:
            lines.append(f"/{command} — {lang.get(f'game-{game.open_suffix}', game.code.replace('_', ' ').title())}")
    lines += [f"/lang — {lang['help-language']}", f"/about — {lang['help-about']}"]
    help_text = "\n".join(lines)
    try:
        await message.answer_photo(START_BANNER_URL, caption=help_text, parse_mode="HTML")
    except TelegramBadRequest:
        await message.answer(help_text, parse_mode="HTML")


def bot_command_menu(language_code: str = "en") -> list[BotCommand]:
    lang = get_language_pack(language_code, respect_chat=False)
    commands = [
        ("start", lang["help-main-menu"]),
        ("baslat", lang["help-main-menu"]),
        ("games", lang["help-games-menu"]),
        ("rehber", lang["help-guide"]),
        ("help", lang["help-guide"]),
        ("siir", lang["help-poem"]),
        ("soz", lang["help-quote"]),
        ("motivasyon", lang["help-motivation"]),
        ("yapayzeka", lang["help-ai"]),
        ("cagir", lang["help-invite"]),
        ("d", lang["help-truth"]),
        ("c", lang["help-dare"]),
        ("sizce", lang["help-poll"]),
        ("skorlar", lang["help-scores"]),
        ("iptal", lang["help-cancel"]),
        ("resetskor", lang["help-reset"]),
        ("lang", lang["help-language"]),
        ("grouplang", lang["group-lang-ask"]),
        ("about", lang["help-about"]),
    ]
    seen = {name for name, _ in commands}
    for game in GAMES:
        for command in game.cmds:
            if command not in seen and len(commands) < 100:
                title = lang.get(f"game-{game.open_suffix}", game.code.replace("_", " ").title())
                commands.append((command, title))
                seen.add(command)
    return [BotCommand(command=name, description=description[:256]) for name, description in commands]
