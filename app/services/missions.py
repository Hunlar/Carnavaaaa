"""Daily and weekly mission definitions and progress helpers."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True, slots=True)
class Mission:
    code: str
    title: str
    target: int
    reward_xp: int
    cadence: str = "daily"


MISSIONS: tuple[Mission, ...] = (
    Mission("play_1", "Play 1 game", 1, 15),
    Mission("play_3", "Play 3 games", 3, 35),
    Mission("win_2", "Win 2 games", 2, 40),
    Mission("play_10", "Play 10 games", 10, 100, "weekly"),
    Mission("win_5", "Win 5 games", 5, 120, "weekly"),
)


def period_key(cadence: str, today: date | None = None) -> str:
    today = today or date.today()
    if cadence == "weekly":
        iso = today.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    return today.isoformat()


def progress_percent(progress: int, target: int) -> int:
    if target <= 0:
        return 100
    return min(100, max(0, round(progress / target * 100)))
