"""Owner-only operational commands. Admins are configured via ADMIN_IDS."""
import asyncio
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import func, select

from app.config import get_settings
from app.db.models import GameRoom, GameSession, RoomStatus, SessionStatus, User
from app.db.session import SessionLocal

router = Router(name="admin")


def _admin_ids() -> set[int]:
    raw = get_settings().admin_ids
    ids: set[int] = set()
    for item in raw.split(","):
        item = item.strip()
        if item.isdigit():
            ids.add(int(item))
    return ids


def _is_admin(message: Message) -> bool:
    return bool(message.from_user and message.from_user.id in _admin_ids())


@router.message(Command("admin"))
async def admin_command(message: Message) -> None:
    if not _is_admin(message) or message.chat.type != "private":
        return
    async with SessionLocal() as db:
        users = await db.scalar(select(func.count(User.id))) or 0
        sessions = await db.scalar(select(func.count(GameSession.id)).where(GameSession.status == SessionStatus.active)) or 0
        rooms = await db.scalar(select(func.count(GameRoom.id)).where(GameRoom.status == RoomStatus.active)) or 0
    await message.answer(
        "🛠 <b>Puffin yönetim paneli</b>\n"
        f"👥 Kullanıcı: {users}\n🎮 Aktif oyun oturumu: {sessions}\n🏠 Aktif oda: {rooms}\n\n"
        "/broadcast mesaj — tüm kullanıcılara duyuru"
    )


@router.message(Command("broadcast"))
async def broadcast_command(message: Message) -> None:
    if not _is_admin(message) or message.chat.type != "private":
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2 or not parts[1].strip():
        await message.answer("Kullanım: /broadcast Duyuru metni")
        return
    async with SessionLocal() as db:
        ids = list((await db.scalars(select(User.telegram_user_id))).all())
    sent = failed = 0
    for telegram_id in ids:
        try:
            await message.bot.send_message(telegram_id, parts[1])
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.04)
    await message.answer(f"📣 Duyuru tamamlandı. Gönderilen: {sent}, başarısız: {failed}.")
