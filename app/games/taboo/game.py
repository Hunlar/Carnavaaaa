"""Taboo party-game engine. Secret cards are sent to the active speaker privately."""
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
    ("Bilgisayar", ["klavye", "fare", "ekran", "internet", "işlemci"]),
    ("Deniz", ["su", "dalga", "plaj", "kum", "yüzmek"]),
    ("Doktor", ["hastane", "muayene", "ilaç", "sağlık", "hasta"]),
    ("Pizza", ["peynir", "hamur", "dilim", "fırın", "domates"]),
    ("Basketbol", ["pot", "smaç", "NBA", "top", "oyuncu"]),
    ("UykU", ["yatak", "rüya", "gece", "yastık", "horlamak"]),
    ("Gitar", ["tel", "müzik", "pena", "akort", "enstrüman"]),
    ("Yağmur", ["şemsiye", "bulut", "ıslak", "damla", "hava"]),
]


def new_game(player_ids: list[int], rng: random.Random | None = None) -> dict[str, Any]:
    if len(player_ids) < 4 or len(set(player_ids)) != len(player_ids):
        raise ValueError("Taboo requires at least four unique players")
    rng = rng or random
    players = list(player_ids)
    rng.shuffle(players)
    teams = {"red": players[::2], "blue": players[1::2]}
    deck = [[word, forbidden] for word, forbidden in CARDS]
    rng.shuffle(deck)
    return {
        "players": players, "teams": teams, "scores": {"red": 0, "blue": 0},
        "deck": deck, "turn": "red", "speaker_index": {"red": 0, "blue": 0},
        "status": "active", "winner": None,
    }


def current_speaker(state: dict[str, Any]) -> int:
    team = state["turn"]
    players = state["teams"][team]
    return players[state["speaker_index"][team] % len(players)]


def current_card(state: dict[str, Any]) -> dict[str, Any] | None:
    if not state["deck"]:
        return None
    word, forbidden = state["deck"][0]
    return {"word": word, "forbidden": list(forbidden)}


def score_card(state: dict[str, Any], outcome: str) -> dict[str, Any]:
    if outcome not in {"correct", "pass", "violation"}:
        raise ValueError("Unknown Taboo outcome")
    if state["status"] != "active" or not state["deck"]:
        raise ValueError("No active Taboo card")
    team = state["turn"]
    if outcome == "correct":
        state["scores"][team] += 1
    elif outcome == "violation":
        state["scores"][team] = max(0, state["scores"][team] - 1)
    state["deck"].pop(0)
    state["speaker_index"][team] += 1
    state["turn"] = "blue" if team == "red" else "red"
    if not state["deck"]:
        state["status"] = "finished"
        if state["scores"]["red"] > state["scores"]["blue"]:
            state["winner"] = "red"
        elif state["scores"]["blue"] > state["scores"]["red"]:
            state["winner"] = "blue"
        else:
            state["winner"] = "draw"
    return state
