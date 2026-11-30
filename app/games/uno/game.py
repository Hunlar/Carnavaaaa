"""Pure UNO rules engine. Telegram handlers persist the returned JSON state."""
from __future__ import annotations

import random
from typing import Any

COLORS = ("red", "yellow", "green", "blue")
VALUES = tuple(str(n) for n in range(10)) + ("skip", "reverse", "draw2")
WILD = ("wild", "wild_draw4")


def make_deck(rng: random.Random | None = None) -> list[dict[str, str]]:
    rng = rng or random
    deck: list[dict[str, str]] = []
    for color in COLORS:
        deck.append({"color": color, "value": "0"})
        for value in VALUES[1:]:
            deck.extend([{"color": color, "value": value}] * 2)
    deck.extend([{"color": "wild", "value": value} for value in WILD for _ in range(4)])
    rng.shuffle(deck)
    return deck


def new_game(player_ids: list[int], rng: random.Random | None = None) -> dict[str, Any]:
    if not 2 <= len(player_ids) <= 10 or len(set(player_ids)) != len(player_ids):
        raise ValueError("UNO requires 2–10 unique players")
    rng = rng or random
    deck = make_deck(rng)
    hands = {str(pid): [deck.pop() for _ in range(7)] for pid in player_ids}
    discard = deck.pop()
    while not discard["value"].isdigit():
        deck.insert(0, discard)
        discard = deck.pop()
    return {
        "players": player_ids, "hands": hands, "draw_pile": deck,
        "discard_pile": [discard], "turn": 0, "direction": 1,
        "chosen_color": discard["color"], "status": "active", "winner": None,
        "drawn_this_turn": False,
    }


def current_player(state: dict[str, Any]) -> int:
    return state["players"][state["turn"]]


def playable_indices(state: dict[str, Any], player_id: int) -> list[int]:
    hand = state["hands"].get(str(player_id), [])
    top = state["discard_pile"][-1]
    chosen = state["chosen_color"]
    has_chosen_color = any(card["color"] == chosen for card in hand)
    return [
        i for i, card in enumerate(hand)
        if (
            (card["color"] == "wild" and (card["value"] != "wild_draw4" or not has_chosen_color))
            or card["color"] == chosen
            or card["value"] == top["value"]
        )
    ]


def _advance(state: dict[str, Any], steps: int = 1) -> None:
    count = len(state["players"])
    state["turn"] = (state["turn"] + state["direction"] * steps) % count
    state["drawn_this_turn"] = False
    state.pop("drawn_card_index", None)


def play_card(state: dict[str, Any], player_id: int, card_index: int, chosen_color: str | None = None) -> dict[str, Any]:
    if state["status"] != "active" or current_player(state) != player_id:
        raise ValueError("Not this player's turn")
    hand = state["hands"][str(player_id)]
    if state.get("drawn_this_turn") and state.get("drawn_card_index") != card_index:
        raise ValueError("After drawing, only the drawn card may be played")
    if not 0 <= card_index < len(hand) or card_index not in playable_indices(state, player_id):
        raise ValueError("Card cannot be played")
    card = hand.pop(card_index)
    state.pop("drawn_card_index", None)
    if card["color"] == "wild":
        if chosen_color not in COLORS:
            hand.insert(card_index, card)
            raise ValueError("A valid color must be chosen for a wild card")
        state["chosen_color"] = chosen_color
    else:
        state["chosen_color"] = card["color"]
    state["discard_pile"].append(card)
    value = card["value"]
    if not hand:
        state["status"] = "finished"
        state["winner"] = player_id
        return state
    if value == "reverse":
        state["direction"] *= -1
        _advance(state, 2 if len(state["players"]) == 2 else 1)
    elif value == "skip":
        _advance(state, 2)
    elif value in {"draw2", "wild_draw4"}:
        target_index = (state["turn"] + state["direction"]) % len(state["players"])
        target = state["players"][target_index]
        _draw_cards(state, target, 2 if value == "draw2" else 4)
        _advance(state, 2)
    else:
        _advance(state)
    return state


def _draw_cards(state: dict[str, Any], player_id: int, amount: int = 1) -> list[dict[str, str]]:
    pile = state["draw_pile"]
    if len(pile) < amount:
        top = state["discard_pile"][-1]
        recycled = state["discard_pile"][:-1]
        random.shuffle(recycled)
        state["draw_pile"] = recycled
        state["discard_pile"] = [top]
        pile = state["draw_pile"]
    cards = [pile.pop() for _ in range(min(amount, len(pile)))]
    state["hands"][str(player_id)].extend(cards)
    return cards


def draw_card(state: dict[str, Any], player_id: int) -> dict[str, Any]:
    if state["status"] != "active" or current_player(state) != player_id or state["drawn_this_turn"]:
        raise ValueError("Cannot draw now")
    cards = _draw_cards(state, player_id, 1)
    state["drawn_this_turn"] = True
    state["drawn_card_index"] = len(state["hands"][str(player_id)]) - 1 if cards else None
    return cards[0] if cards else {}


def pass_turn(state: dict[str, Any], player_id: int) -> dict[str, Any]:
    if state["status"] != "active" or current_player(state) != player_id or not state["drawn_this_turn"]:
        raise ValueError("You can pass only after drawing")
    _advance(state)
    return state
