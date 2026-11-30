"""Codenames board/state engine; clue validation and Telegram UI are separate."""
from __future__ import annotations

import random
from typing import Any

WORDS = [
"AKASYA","ANAHTAR","ARABA","AY","BALIK","BULUT","CAM","ÇİÇEK","ÇÖL","DENİZ",
"DÜNYA","ELMA","FİLM","GEMİ","GÖL","GÜNEŞ","HALI","HAVA","KART","KEMAN",
"KÖPRÜ","KULE","LİMON","MASA","MİSAFİR","NEHİR","OKUL","ORMAN","PİYANO","ROBOT",
"SAAT","SANDALYE","SAVAŞ","ŞEKER","TAÇ","TAŞ","TELEFON","TREN","UZAY","YILDIZ"
]


def new_game(rng: random.Random | None = None) -> dict[str, Any]:
    rng = rng or random
    words = rng.sample(WORDS, 25)
    roles = ["red"] * 9 + ["blue"] * 8 + ["neutral"] * 7 + ["assassin"]
    rng.shuffle(roles)
    return {
        "words": words, "roles": roles, "revealed": [False] * 25,
        "turn": "red", "red_remaining": 9, "blue_remaining": 8,
        "status": "active", "winner": None,
    }


def reveal(state: dict[str, Any], index: int, team: str) -> dict[str, Any]:
    if state["status"] != "active" or team != state["turn"]:
        raise ValueError("Not this team's turn")
    if not 0 <= index < 25 or state["revealed"][index]:
        raise ValueError("Invalid or already revealed card")
    state["revealed"][index] = True
    role = state["roles"][index]
    if role == "assassin":
        state["status"], state["winner"] = "finished", ("blue" if team == "red" else "red")
    elif role in {"red", "blue"}:
        key = f"{role}_remaining"
        state[key] -= 1
        if state[key] == 0:
            state["status"], state["winner"] = "finished", role
        elif role != team:
            state["turn"] = "blue" if team == "red" else "red"
    else:
        state["turn"] = "blue" if team == "red" else "red"
    return state
