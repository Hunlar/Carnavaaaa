import unittest

from app.games.uno.game import make_deck, new_game, playable_indices, current_player
from app.games.taboo.game import new_round, current_card, score_card
from app.games.codenames.game import new_game as new_codenames_game, reveal


class UnoTests(unittest.TestCase):
    def test_deck_has_108_cards(self):
        self.assertEqual(len(make_deck()), 108)

    def test_game_deals_seven_cards_each(self):
        state = new_game([11, 22, 33])
        self.assertEqual([len(state["hands"][str(pid)]) for pid in [11, 22, 33]], [7, 7, 7])
        self.assertEqual(current_player(state), 11)

    def test_invalid_player_count(self):
        with self.assertRaises(ValueError):
            new_game([1])


class TabooTests(unittest.TestCase):
    def test_round_has_a_card_and_scores_correct_guess(self):
        state = new_round([1, 2])
        self.assertIsNotNone(current_card(state))
        score_card(state, "correct")
        self.assertEqual(sum(state["scores"].values()), 1)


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
