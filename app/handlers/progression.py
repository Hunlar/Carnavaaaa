from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select

from app.db.models import Achievement, MissionProgress, UserAchievement
from app.db.session import SessionLocal
from app.services.missions import MISSIONS, period_key
from app.services.progression import claim_mission
from app.services.users import upsert_user

router = Router(name="progression")


@router.message(Command("missions"))
async def missions_command(message: Message) -> None:
    if not message.from_user:
        return
    user = await upsert_user(message.from_user)
    tz_name = (user.settings or {}).get("timezone", "UTC")
    try:
        today = datetime.now(ZoneInfo(tz_name)).date()
    except Exception:
        today = datetime.now(timezone.utc).date()
    async with SessionLocal() as db:
        result = await db.execute(select(MissionProgress).where(MissionProgress.user_id == user.id))
        rows = {(r.mission_code, r.period_key): r for r in result.scalars().all()}
        lines = ["🎯 *Görevlerin*"]
        buttons = []
        for mission in MISSIONS:
            row = rows.get((mission.code, period_key(mission.cadence, today)))
            progress = row.progress if row else 0
            claimed = bool(row and row.claimed_at)
            completed = bool(row and row.completed_at)
            status = "✅ Alındı" if claimed else ("🎁 Ödül hazır" if completed else f"{progress}/{mission.target}")
            cadence = "Haftalık" if mission.cadence == "weekly" else "Günlük"
            lines.append(f"• *{mission.title}* ({cadence}): {status} — {mission.reward_xp} XP")
            if completed and not claimed:
                buttons.append([InlineKeyboardButton(text=f"🎁 {mission.title} ödülünü al", callback_data=f"mission:claim:{mission.code}")])
        markup = InlineKeyboardMarkup(inline_keyboard=buttons) if buttons else None
        await message.answer("\n".join(lines), reply_markup=markup)


@router.callback_query(F.data.startswith("mission:claim:"))
async def mission_claim_callback(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    user = await upsert_user(callback.from_user)
    code = callback.data.rsplit(":", 1)[-1]
    async with SessionLocal() as db:
        ok, reward = await claim_mission(db, user.id, code)
        if ok:
            await db.commit()
    await callback.answer(f"🎉 {reward} XP kazandın!" if ok else "Bu görev henüz tamamlanmadı veya ödülü zaten alındı.", show_alert=True)


@router.message(Command("achievements"))
async def achievements_command(message: Message) -> None:
    if not message.from_user:
        return
    user = await upsert_user(message.from_user)
    async with SessionLocal() as db:
        result = await db.execute(
            select(Achievement, UserAchievement.unlocked_at)
            .join(UserAchievement, UserAchievement.achievement_id == Achievement.id)
            .where(UserAchievement.user_id == user.id)
            .order_by(UserAchievement.unlocked_at.desc())
        )
        rows = result.all()
    if not rows:
        await message.answer("🏅 Henüz başarım açmadın. Oyun oyna ve ilk başarımını kazan!")
        return
    lines = ["🏅 *Başarımların*"]
    for achievement, unlocked_at in rows:
        lines.append(f"• *{achievement.title}* — {achievement.description} (+{achievement.xp_reward} XP)")
    await message.answer("\n".join(lines))
