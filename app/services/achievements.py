"""Achievement catalogue and deterministic unlock evaluation."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AchievementDef:
    code: str
    title: str
    description: str
    xp_reward: int


ACHIEVEMENTS: tuple[AchievementDef, ...] = (
    AchievementDef("first_game", "First Steps", "Finish your first game.", 25),
    AchievementDef("first_win", "Winner", "Win your first game.", 50),
    AchievementDef("games_10", "Regular", "Finish 10 games.", 75),
    AchievementDef("games_100", "Veteran", "Finish 100 games.", 250),
    AchievementDef("wins_10", "On a Roll", "Win 10 games.", 150),
    AchievementDef("streak_5", "Unstoppable", "Reach a five-win streak.", 200),
)


def eligible_achievements(*, played: int, wins: int, current_streak: int) -> list[str]:
    unlocked: list[str] = []
    if played >= 1:
        unlocked.append("first_game")
    if wins >= 1:
        unlocked.append("first_win")
    if played >= 10:
        unlocked.append("games_10")
    if played >= 100:
        unlocked.append("games_100")
    if wins >= 10:
        unlocked.append("wins_10")
    if current_streak >= 5:
        unlocked.append("streak_5")
    return unlocked
