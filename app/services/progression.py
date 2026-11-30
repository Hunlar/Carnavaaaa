"""Database-backed daily/weekly missions and achievement unlocks."""
from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from sqlalchemy import func, select
from app.db.models import Achievement, GameStat, MissionProgress, User, UserAchievement
from app.services.achievements import ACHIEVEMENTS, eligible_achievements
from app.services.missions import MISSIONS, period_key


async def record_result_progress(db, user_id: int, result: str) -> list[str]:
    now = datetime.now(timezone.utc)
    unlocked: list[str] = []
    stats = (await db.execute(select(
        func.coalesce(func.sum(GameStat.played), 0),
        func.coalesce(func.sum(GameStat.wins), 0),
    ).where(GameStat.user_id == user_id))).one()
    played, wins = int(stats[0]), int(stats[1])
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    streak = int(user.current_win_streak or 0) if user else 0
    tz_name = ((user.settings or {}).get("timezone", "UTC")) if user else "UTC"
    try:
        today = datetime.now(ZoneInfo(tz_name)).date()
    except Exception:
        today = now.date()

    for mission in MISSIONS:
        if mission.code.startswith("win_") and result != "win":
            continue
        key = period_key(mission.cadence, today)
        row = (await db.execute(select(MissionProgress).where(
            MissionProgress.user_id == user_id,
            MissionProgress.mission_code == mission.code,
            MissionProgress.period_key == key,
        ).with_for_update())).scalar_one_or_none()
        if row is None:
            row = MissionProgress(user_id=user_id, mission_code=mission.code, period_key=key, progress=0)
            db.add(row)
            await db.flush()
        if row.completed_at is None:
            row.progress += 1
            if row.progress >= mission.target:
                row.completed_at = now

    eligible = eligible_achievements(played=played, wins=wins, current_streak=streak)
    for definition in ACHIEVEMENTS:
        if definition.code not in eligible:
            continue
        achievement = (await db.execute(select(Achievement).where(Achievement.code == definition.code))).scalar_one_or_none()
        if achievement is None:
            achievement = Achievement(code=definition.code, title=definition.title,
                                      description=definition.description, xp_reward=definition.xp_reward)
            db.add(achievement)
            await db.flush()
        existing = (await db.execute(select(UserAchievement).where(
            UserAchievement.user_id == user_id,
            UserAchievement.achievement_id == achievement.id,
        ))).scalar_one_or_none()
        if existing is None:
            db.add(UserAchievement(user_id=user_id, achievement_id=achievement.id))
            if user:
                user.xp = (user.xp or 0) + definition.xp_reward
            unlocked.append(definition.code)
    return unlocked


async def get_mission_rows(db, user_id: int):
    from app.services.missions import period_key
    from app.db.models import MissionProgress
    result = await db.execute(select(MissionProgress).where(MissionProgress.user_id == user_id))
    rows = {(r.mission_code, r.period_key): r for r in result.scalars().all()}
    return [
        (m, rows.get((m.code, period_key(m.cadence))))
        for m in MISSIONS
    ]


async def claim_mission(db, user_id: int, mission_code: str) -> tuple[bool, int]:
    from app.db.models import MissionProgress
    from app.services.missions import period_key
    mission = next((m for m in MISSIONS if m.code == mission_code), None)
    if mission is None:
        return False, 0
    user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
    if user is None:
        return False, 0
    tz_name = (user.settings or {}).get("timezone", "UTC")
    try:
        today = datetime.now(ZoneInfo(tz_name)).date()
    except Exception:
        today = datetime.now(timezone.utc).date()
    key = period_key(mission.cadence, today)
    row = (await db.execute(select(MissionProgress).where(
        MissionProgress.user_id == user_id, MissionProgress.mission_code == mission_code,
        MissionProgress.period_key == key,
    ).with_for_update())).scalar_one_or_none()
    if row is None or row.completed_at is None or row.claimed_at is not None:
        return False, 0
    user.xp = (user.xp or 0) + mission.reward_xp
    row.claimed_at = datetime.now(timezone.utc)
    return True, mission.reward_xp
