"""Shared, game-specific room capacity rules."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RoomRules:
    min_players: int
    max_players: int
    allow_spectators: bool = False
    allow_teams: bool = False

    def __post_init__(self) -> None:
        if self.min_players < 1:
            raise ValueError("min_players must be at least 1")
        if self.max_players < self.min_players:
            raise ValueError("max_players cannot be lower than min_players")

    def can_join(self, current_players: int) -> bool:
        return current_players < self.max_players

    def can_start(self, current_players: int) -> bool:
        return self.min_players <= current_players <= self.max_players


ROOM_RULES: dict[str, RoomRules] = {
    "tic_tac_toe": RoomRules(2, 2),
    "four_in_row": RoomRules(2, 2),
    "battleship": RoomRules(2, 2),
    "sheep_wolves": RoomRules(2, 2),
    "memory": RoomRules(1, 8),
    "blackjack": RoomRules(1, 7),
    "ropasci": RoomRules(2, 2),
    "rpssl": RoomRules(2, 2),
    "uno": RoomRules(2, 10),
    "taboo": RoomRules(4, 20, allow_teams=True),
    "codenames": RoomRules(4, 20, allow_teams=True),
    "quiz": RoomRules(2, 50),
    "wordchain": RoomRules(2, 20),
}


def get_room_rules(game_code: str) -> RoomRules:
    return ROOM_RULES.get(game_code, RoomRules(2, 2))

PLAYABLE_ROOM_GAMES = frozenset({"uno", "taboo", "codenames", "quiz", "wordchain"})
