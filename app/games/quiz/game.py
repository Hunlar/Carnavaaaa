"""Multiplayer quiz engine with answer-once-per-question scoring."""
from __future__ import annotations

import random
from typing import Any

QUESTIONS = [
    ("Türkiye'nin başkenti neresidir?", ["İstanbul", "Ankara", "İzmir", "Bursa"], 1),
    ("Bir haftada kaç gün vardır?", ["5", "6", "7", "8"], 2),
    ("Güneş sistemindeki en büyük gezegen hangisidir?", ["Mars", "Dünya", "Jüpiter", "Venüs"], 2),
    ("Suyun kimyasal formülü nedir?", ["CO2", "H2O", "O2", "NaCl"], 1),
    ("Minecraft'ta Creeper ne zaman patlar?", ["Oyuncuya yaklaşınca", "Suya girince", "Gündüz olunca", "Zıplayınca"], 0),
    ("Dünyanın en büyük okyanusu hangisidir?", ["Atlas", "Hint", "Arktik", "Pasifik"], 3),
    ("Bir üçgenin iç açılarının toplamı kaç derecedir?", ["90", "180", "270", "360"], 1),
    ("İstiklal Marşı'nın yazarı kimdir?", ["Mehmet Akif Ersoy", "Namık Kemal", "Tevfik Fikret", "Yahya Kemal"], 0),
    ("En hızlı kara hayvanı hangisidir?", ["Aslan", "Çita", "At", "Kurt"], 1),
    ("HTML ne için kullanılır?", ["Web sayfası yapısı", "Veritabanı", "İşletim sistemi", "Grafik kartı"], 0),
    ("Dünya'nın doğal uydusu hangisidir?", ["Güneş", "Mars", "Ay", "Europa"], 2),
    ("Satrançta oyun başında her oyuncunun kaç taşı vardır?", ["12", "14", "16", "18"], 2),
    ("Işık hızı yaklaşık kaç km/s'dir?", ["30.000", "150.000", "300.000", "3.000.000"], 2),
    ("Python'da liste hangi parantezle yazılır?", ["{}", "[]", "()", "<>"], 1),
    ("Türkiye hangi iki kıta üzerinde yer alır?", ["Avrupa-Afrika", "Asya-Avrupa", "Asya-Amerika", "Avrupa-Güney Amerika"], 1),
]


def new_game(player_ids: list[int], owner_user_id: int, rng: random.Random | None = None) -> dict[str, Any]:
    if not player_ids or len(set(player_ids)) != len(player_ids):
        raise ValueError("Quiz requires unique players")
    rng = rng or random
    questions = list(QUESTIONS)
    rng.shuffle(questions)
    return {
        "players": list(player_ids), "owner_user_id": owner_user_id,
        "questions": [[q, options, answer] for q, options, answer in questions],
        "index": 0, "scores": {str(pid): 0 for pid in player_ids},
        "answered": [], "status": "active", "winner": None,
    }


def current_question(state: dict[str, Any]) -> dict[str, Any]:
    q, options, _ = state["questions"][state["index"]]
    return {"question": q, "options": list(options), "number": state["index"] + 1,
            "total": len(state["questions"])}


def answer_question(state: dict[str, Any], user_id: int, option_index: int) -> bool:
    if state["status"] != "active" or user_id not in state["players"]:
        raise ValueError("Not an active quiz player")
    if user_id in state["answered"]:
        raise ValueError("You have already answered this question")
    _, options, correct_index = state["questions"][state["index"]]
    if not 0 <= option_index < len(options):
        raise ValueError("Invalid answer")
    state["answered"].append(user_id)
    correct = option_index == correct_index
    if correct:
        state["scores"][str(user_id)] += 1
    return correct


def next_question(state: dict[str, Any]) -> dict[str, Any]:
    if state["status"] != "active":
        raise ValueError("Quiz is not active")
    if state["index"] + 1 >= len(state["questions"]):
        state["status"] = "finished"
        highest = max(state["scores"].values())
        winners = [int(uid) for uid, score in state["scores"].items() if score == highest]
        state["winner"] = winners[0] if len(winners) == 1 else None
        return state
    state["index"] += 1
    state["answered"] = []
    return state
