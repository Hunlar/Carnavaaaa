import random
import unittest

from app.games.uno.game import make_deck, new_game, playable_indices, current_player, draw_card, pass_turn
from app.games.taboo.game import new_game as new_taboo_game, current_card, score_card, current_speaker
from app.games.codenames.game import new_game as new_codenames_game, reveal
from app.games.quiz.game import new_game as new_quiz_game, current_question as current_quiz_question, answer_question, next_question
from app.games.wordchain.game import new_game as new_wordchain_game, play_word, normalize_word
from app.games.common.room_rules import RoomRules, get_room_rules
from app.services.achievements import eligible_achievements
from app.services.missions import progress_percent


class UnoTests(unittest.TestCase):
    def test_deck_has_108_cards(self):
        self.assertEqual(len(make_deck()), 108)

    def test_game_deals_seven_cards_each(self):
        state = new_game([11, 22, 33])
        self.assertEqual([len(state["hands"][str(pid)]) for pid in [11, 22, 33]], [7, 7, 7])
        self.assertEqual(current_player(state), 11)

    def test_draw_then_pass_advances_turn(self):
        state = new_game([11, 22], rng=random.Random(4))
        draw_card(state, 11)
        self.assertTrue(state["drawn_this_turn"])
        self.assertEqual(state["drawn_card_index"], 7)
        pass_turn(state, 11)
        self.assertEqual(current_player(state), 22)

    def test_wild_draw_four_is_not_legal_with_matching_color(self):
        state = {
            "players": [1, 2], "turn": 0,
            "hands": {"1": [
                {"color": "red", "value": "4"},
                {"color": "wild", "value": "wild_draw4"},
            ]},
            "discard_pile": [{"color": "red", "value": "2"}],
            "chosen_color": "red",
        }
        self.assertEqual(playable_indices(state, 1), [0])

    def test_invalid_player_count(self):
        with self.assertRaises(ValueError):
            new_game([1])


class PlatformRulesTests(unittest.TestCase):
    def test_capacity_rules(self):
        rules = RoomRules(2, 4)
        self.assertFalse(rules.can_start(1))
        self.assertTrue(rules.can_start(2))
        self.assertTrue(rules.can_join(3))
        self.assertFalse(rules.can_join(4))

    def test_supported_multiplayer_catalogue(self):
        self.assertEqual(get_room_rules("uno").max_players, 10)
        self.assertEqual(get_room_rules("taboo").min_players, 4)

    def test_achievement_thresholds(self):
        self.assertIn("first_game", eligible_achievements(played=1, wins=0, current_streak=0))
        self.assertIn("streak_5", eligible_achievements(played=5, wins=5, current_streak=5))

    def test_mission_progress_clamps(self):
        self.assertEqual(progress_percent(9, 3), 100)
        self.assertEqual(progress_percent(1, 4), 25)


class TabooTests(unittest.TestCase):
    def test_multiplayer_teams_and_speaker(self):
        state = new_taboo_game([1, 2, 3, 4])
        self.assertEqual(len(state["teams"]["red"]), 2)
        self.assertEqual(len(state["teams"]["blue"]), 2)
        self.assertIn(current_speaker(state), state["teams"]["red"])
        self.assertIsNotNone(current_card(state))
        score_card(state, "correct")
        self.assertEqual(sum(state["scores"].values()), 1)




class WordChainTests(unittest.TestCase):
    def test_turn_and_last_letter_rule(self):
        state = new_wordchain_game([1, 2])
        play_word(state, 1, "armut")
        self.assertEqual(state["turn"], 1)
        self.assertEqual(state["scores"]["1"], 1)
        play_word(state, 2, "tarla")
        self.assertEqual(state["turn"], 0)

    def test_turkish_dotted_i_normalization(self):
        self.assertEqual(normalize_word("İnek"), "inek")

    def test_repeated_and_wrong_letter_rejected(self):
        state = new_wordchain_game([1, 2])
        with self.assertRaises(ValueError):
            play_word(state, 1, "masa")
        with self.assertRaises(ValueError):
            play_word(state, 1, "elma")


class QuizTests(unittest.TestCase):
    def test_players_can_answer_once_and_score(self):
        state = new_quiz_game([10, 20], owner_user_id=10, rng=random.Random(2))
        question = current_quiz_question(state)
        correct_index = state["questions"][0][2]
        self.assertTrue(answer_question(state, 10, correct_index))
        with self.assertRaises(ValueError):
            answer_question(state, 10, correct_index)
        self.assertEqual(state["scores"]["10"], 1)
        self.assertEqual(question["number"], 1)

    def test_next_question_advances(self):
        state = new_quiz_game([10, 20], owner_user_id=10, rng=random.Random(2))
        next_question(state)
        self.assertEqual(current_quiz_question(state)["number"], 2)

class CodenamesTests(unittest.TestCase):
    def test_board_has_25_unique_words_and_role_counts(self):
        state = new_codenames_game()
        self.assertEqual(len(state["words"]), 25)
        self.assertEqual(len(set(state["words"])), 25)
        self.assertEqual(state["roles"].count("assassin"), 1)
        self.assertEqual(state["roles"].count("red"), 9)
        self.assertEqual(state["roles"].count("blue"), 8)

    def test_assassin_ends_game_for_other_team(self):
        state = new_codenames_game()
        index = state["roles"].index("assassin")
        reveal(state, index, "red")
        self.assertEqual(state["status"], "finished")
        self.assertEqual(state["winner"], "blue")


if __name__ == "__main__":
    unittest.main()
