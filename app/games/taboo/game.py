"""Lightweight Taboo round engine with a replaceable card catalogue."""
from __future__ import annotations

import random
from typing import Any

CARDS = [
    ("Güneş", ["ışık", "sıcak", "gündüz", "gökyüzü", "yıldız"]),
    ("Futbol", ["top", "gol", "kaleci", "saha", "takım"]),
    ("Telefon", ["arama", "ekran", "mesaj", "cep", "uygulama"]),
    ("Kahve", ["fincan", "kafein", "çekirdek", "içecek", "süt"]),
    ("Minecraft", ["blok", "zombi", "kazma", "Steve", "inşa"]),
    ("İstanbul", ["Boğaz", "köprü", "şehir", "Türkiye", "Marmara"]),
    ("Kütüphane", ["kitap", "sessiz", "okumak", "raf", "ödünç"]),
    ("Uçak", ["pilot", "hava", "kanat", "bilet", "yolculuk"]),
]


def new_round(team_ids: list[int], rng: random.Random | None = None) -> dict[str, Any]:
    if len(team_ids) < 2:
        raise ValueError("Tabu requires at least two teams")
    rng = rng or random
    deck = list(CARDS)
    rng.shuffle(deck)
    return {"teams": team_ids, "scores": {str(t): 0 for t in team_ids},
            "deck": [[word, forbidden] for word, forbidden in deck],
            "turn": 0, "round": 1, "status": "active"}


def current_card(state: dict[str, Any]) -> dict[str, Any] | None:
    if not state["deck"]:
        return None
    word, forbidden = state["deck"][0]
    return {"word": word, "forbidden": list(forbidden)}


def score_card(state: dict[str, Any], outcome: str) -> dict[str, Any]:
    if outcome not in {"correct", "pass", "violation"}:
        raise ValueError("Unknown Taboo outcome")
    if not state["deck"]:
        state["status"] = "finished"
        return state
    team = str(state["teams"][state["turn"]])
    if outcome == "correct":
        state["scores"][team] += 1
    elif outcome == "violation":
        state["scores"][team] = max(0, state["scores"][team] - 1)
    state["deck"].pop(0)
    if not state["deck"]:
        state["status"] = "finished"
    return state
