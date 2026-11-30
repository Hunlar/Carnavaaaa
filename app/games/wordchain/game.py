"""Multiplayer Turkish word-chain engine."""
from __future__ import annotations

from typing import Any

TURKISH_FOLD = str.maketrans({"ı": "i", "İ": "i", "ğ": "g", "ü": "u", "ş": "s", "ö": "o", "ç": "c"})


def normalize_word(word: str) -> str:
    return word.strip().casefold().replace("i\\u0307", "i").translate(TURKISH_FOLD)


def new_game(player_ids: list[int], starter_word: str = "elma") -> dict[str, Any]:
    if len(player_ids) < 2 or len(set(player_ids)) != len(player_ids):
        raise ValueError("Word chain requires at least two unique players")
    word = normalize_word(starter_word)
    if len(word) < 2 or not word.isalpha():
        raise ValueError("Invalid starter word")
    return {
        "players": list(player_ids), "turn": 0, "words": [starter_word.strip()],
        "used": [word], "scores": {str(pid): 0 for pid in player_ids},
        "status": "active", "winner": None,
    }


def current_player(state: dict[str, Any]) -> int:
    return state["players"][state["turn"]]


def play_word(state: dict[str, Any], player_id: int, word: str) -> str:
    if state["status"] != "active" or current_player(state) != player_id:
        raise ValueError("Not this player's turn")
    clean = word.strip()
    normalized = normalize_word(clean)
    if len(normalized) < 2 or not normalized.isalpha():
        raise ValueError("Enter a word with at least two letters")
    if normalized in state["used"]:
        raise ValueError("This word has already been used")
    previous = normalize_word(state["words"][-1])
    if normalized[0] != previous[-1]:
        raise ValueError(f"Your word must start with '{previous[-1]}'")
    state["words"].append(clean)
    state["used"].append(normalized)
    state["scores"][str(player_id)] += 1
    state["turn"] = (state["turn"] + 1) % len(state["players"])
    return clean
