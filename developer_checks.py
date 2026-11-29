"""AI-generated development diagnostics, separate from student-authored tests.

Run with Python and a working Tkinter desktop session. GUI checks briefly
open windows. All history writes go to temporary directories.
"""

from collections import Counter
from pathlib import Path
import runpy
import shutil
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

import fun_game as game


def inventory(state):
    """Count physical cards in the piles, hands, and pending draw."""
    cards = state["deck"] + state["discard"]
    cards += [card for hand in state["hands"] for card in hand if card is not None]
    if state["drawn"] is not None:
        cards.append(state["drawn"])
    return Counter(cards)


def fixture(hands, deck, discard):
    """Create a small, deterministic position at the beginning of a turn."""
    state = game.setup_game(len(hands))
    state.update(hands=hands, deck=deck, discard=discard)
    game.start_play(state)
    return state


class MechanicsChecks(unittest.TestCase):
    """Exercise rules and state changes without depending on shuffled draws."""

    def test_deck_and_initial_deal_for_each_player_count(self):
        """Check the full deck, two equal jokers, and four slots per player."""
        ranks = "A 2 3 4 5 6 7 8 9 10 J Q K".split()
        expected = Counter((rank, suit) for rank in ranks for suit in ("Clubs", "Diamonds", "Hearts", "Spades"))
        expected[("Joker", "")] = 2
        for count in range(2, 7):
            with self.subTest(players=count):
                state = game.setup_game(count)
                self.assertEqual(inventory(state), expected)
                self.assertEqual([len(hand) for hand in state["hands"]], [4] * count)
                self.assertEqual(len(state["deck"]), 53 - count * 4)
                self.assertEqual(len(state["discard"]), 1)
                self.assertFalse(state["stick_open"])

    def test_invalid_player_counts(self):
        """Reject out-of-range values and non-integer input."""
        for count in (0, 1, 7, -1, 2.5, "3", None, True):
            with self.subTest(count=count), self.assertRaises(ValueError):
                game.setup_game(count)

    def test_initial_peek_is_private_and_single_use(self):
        """Return exactly the player's near row and disable setup peeks during play."""
        state = game.setup_game(2)
        self.assertEqual(game.initial_peek(state, 0), tuple(state["hands"][0][2:]))
        with self.assertRaises(ValueError):
            game.initial_peek(state, 0)
        game.start_play(state)
        with self.assertRaises(ValueError):
            game.initial_peek(state, 1)

    def test_draw_swap_direct_discard_and_card_conservation(self):
        """Verify play paths from both piles and reject duplicate draws."""
        state = fixture([[("4", "Clubs")], [("3", "Hearts")]],
                        [("6", "Diamonds"), ("7", "Clubs")], [("5", "Spades")])
        original = inventory(state)
        self.assertEqual(game.draw_card(state, "deck"), ("7", "Clubs"))
        with self.assertRaises(ValueError):
            game.draw_card(state, "deck")
        self.assertEqual(inventory(state), original)
        self.assertEqual(game.play_drawn(state, replacement=0), ())
        self.assertEqual(state["hands"][0][0], ("7", "Clubs"))
        self.assertEqual(state["discard"][-1], ("4", "Clubs"))
        game.finish_turn(state)
        self.assertEqual(game.draw_card(state, "discard"), ("4", "Clubs"))
        with self.assertRaises(ValueError):
            game.play_drawn(state)
        game.play_drawn(state, replacement=0)
        game.finish_turn(state)
        game.draw_card(state, "deck")
        game.play_drawn(state)
        self.assertEqual(state["discard"][-1], ("6", "Diamonds"))
        self.assertEqual(inventory(state), original)

    def test_special_abilities(self):
        """Check every trigger rank, both black-king choices, and power timing."""
        own, other = ("A", "Clubs"), ("2", "Diamonds")
        scenarios = [
            ("7", (0, None, None), (own,), False, False),
            ("8", (0, None, None), (own,), False, False),
            ("9", (None, 1, 0), (other,), False, False),
            ("10", (None, 1, 0), (other,), False, False),
            ("J", (0, 1, 0), (), False, True),
            ("Q", (0, 1, 0), (), False, True),
            ("K", (0, 1, 0), (), False, False),
            ("K", (0, 1, 0), (), True, True),
        ]
        for rank, targets, revealed, confirm, switched in scenarios:
            with self.subTest(rank=rank, confirm=confirm):
                state = fixture([[own], [other]], [(rank, "Spades")], [("3", "Clubs")])
                before = inventory(state)
                game.draw_card(state, "deck")
                callback = unittest.mock.Mock(return_value=confirm)
                self.assertEqual(game.play_drawn(state, targets=targets, confirm_swap=callback), revealed)
                if rank == "K":
                    callback.assert_called_once_with(own, other)
                else:
                    callback.assert_not_called()
                self.assertEqual(state["hands"], [[other], [own]] if switched else [[own], [other]])
                self.assertEqual(inventory(state), before)
        self.assertIsNone(game.special_action(("K", "Hearts")))
        state = fixture([[own], [other]], [], [("J", "Clubs")])
        game.draw_card(state, "discard")
        with self.assertRaises(ValueError):
            game.play_drawn(state, targets=(0, 1, 0))

    def test_self_stick_closes_opportunity(self):
        """A match removes the card and denies a second successful claim."""
        state = fixture([[("5", "Clubs")], [("5", "Hearts")]], [("5", "Spades")], [("3", "Clubs")])
        before = inventory(state)
        game.draw_card(state, "deck")
        game.play_drawn(state)
        self.assertEqual(game.stick_card(state, 1, 1, 0), "matched")
        self.assertEqual(state["hands"][1], [None])
        with self.assertRaises(ValueError):
            game.stick_card(state, 0, 0, 0)
        self.assertEqual(inventory(state), before)

    def test_opponent_stick_and_penalty(self):
        """Keep a missed target in place, then transfer the correct claimant's card."""
        own, target, penalty = ("3", "Clubs"), ("5", "Hearts"), ("9", "Diamonds")
        state = fixture([[own], [target], [("4", "Hearts")]], [penalty, ("5", "Spades")], [("A", "Clubs")])
        before = inventory(state)
        game.draw_card(state, "deck")
        game.play_drawn(state)
        self.assertEqual(game.stick_card(state, 2, 0, 0, 0), "penalty")
        self.assertEqual(state["hands"][0], [own])
        self.assertEqual(state["hands"][2][-1], penalty)
        self.assertEqual(game.stick_card(state, 0, 1, 0, 0), "matched")
        self.assertEqual(state["hands"][:2], [[None], [own]])
        self.assertEqual(inventory(state), before)

    def test_cambio_requires_turn_start_and_gives_one_final_turn_each(self):
        """Reject a late or repeated call and skip the caller in every supported size."""
        for count in range(2, 7):
            with self.subTest(players=count):
                state = game.setup_game(count)
                game.start_play(state)
                before = inventory(state)
                game.draw_card(state, "deck")
                with self.assertRaises(ValueError):
                    game.call_cambio(state)
                game.play_drawn(state)
                game.finish_turn(state)
                game.call_cambio(state)
                self.assertEqual(state["caller"], 1)
                with self.assertRaises(ValueError):
                    game.call_cambio(state)
                for player in list(range(2, count)) + [0]:
                    self.assertEqual(state["turn"], player)
                    game.draw_card(state, "deck")
                    game.play_drawn(state, replacement=0)
                    self.assertEqual(inventory(state), before)
                    game.finish_turn(state)
                self.assertEqual((state["phase"], state["remaining"]), ("finished", 0))

    def test_scoring_and_ties(self):
        """Check points, the lowest score, caller exclusion, and unresolved ties."""
        for rank, suit, points in [
            ("A", "Spades", 1), ("2", "Spades", 2), ("10", "Spades", 10),
            ("J", "Hearts", 10), ("Q", "Clubs", 10), ("K", "Spades", 10),
            ("K", "Hearts", -1), ("Joker", "", 0),
        ]:
            with self.subTest(card=(rank, suit)):
                self.assertEqual(game.card_points((rank, suit)), points)
        state = {"phase": "finished", "caller": 0,
                 "hands": [[("A", "Clubs")], [("K", "Hearts"), ("2", "Hearts")], [("Joker", ""), ("A", "Spades")]]}
        self.assertEqual(game.round_result(state), ([1, 1, 1], [2]))
        state["hands"][1] = [("Joker", ""), ("A", "Hearts")]
        self.assertEqual(game.round_result(state), ([1, 1, 1], [1, 2]))
        state["hands"][2] = [("K", "Diamonds")]
        self.assertEqual(game.round_result(state), ([1, 1, -1], [2]))

    def test_recycling_and_exhausted_penalty(self):
        """Keep the public discard in place and skip a penalty if no card remains."""
        old, top = ("3", "Clubs"), ("5", "Clubs")
        state = fixture([[("4", "Clubs")], [("5", "Hearts")]], [], [old, top])
        before = inventory(state)
        self.assertTrue(game.add_penalty(state, 0))
        self.assertEqual(state["hands"][0][-1], old)
        self.assertEqual(state["discard"], [top])
        self.assertFalse(game.add_penalty(state, 0))
        self.assertEqual(inventory(state), before)


class HistoryChecks(unittest.TestCase):
    """Verify local history without touching players' real histories."""

    def test_missing_and_malformed_history(self):
        """Keep valid scores readable around malformed and truncated records."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scores.jsonl"
            self.assertEqual(game.load_history(path), ([], 0))
            game.save_result(["S", "J"], [3, 4], [0], path)
            with path.open("ab") as history:
                history.write(b'broken\n{"scores":{"\\ud800":1},"winners":["\\ud800"]}\n{}\n\xff')
            game.save_result(["S", "J"], [6, 2], [1], path)
            records, skipped = game.load_history(path)
            self.assertEqual(skipped, 4)
            self.assertEqual([record["winners"] for record in records], [["S"], ["J"]])


def widgets(parent):
    """Yield the current screen's widgets recursively."""
    for child in parent.winfo_children():
        yield child
        yield from widgets(child)


class DesktopChecks(unittest.TestCase):
    """Exercise real widgets and the standalone entry point."""

    def setUp(self):
        """Open the game and redirect saves into a temporary folder."""
        self.directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(Path, "home", return_value=Path(self.directory)))
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.app = game.CambioApp(self.root)
        self.root.update()

    def click(self, text):
        """Invoke a visible, enabled button and process pending layout events."""
        button = next(widget for widget in widgets(self.root) if isinstance(widget, ttk.Button) and widget["text"] == text)
        self.assertTrue(button.winfo_ismapped(), text)
        self.assertFalse(button.instate(["disabled"]), text)
        button.invoke()
        self.root.update()

    def count_faces(self):
        """Count face-up card rectangles drawn on the current screen."""
        return sum(
            widget.type(item) == "rectangle" and widget.itemcget(item, "fill") == game.CREAM
            for widget in widgets(self.root) if isinstance(widget, tk.Canvas)
            for item in widget.find_all()
        )

    def select_first_card(self):
        """Click the first selectable hidden card on a target screen."""
        card = next(widget for widget in widgets(self.root)
                    if isinstance(widget, tk.Canvas) and widget.bind("<Button-1>"))
        card.event_generate("<Button-1>", x=16, y=20)
        self.root.update()

    def test_private_screens_and_layout_for_two_to_six_players(self):
        """Show only authorized faces and fit all stick controls with long names."""
        self.root.geometry("780x540")
        for count in range(2, 7):
            with self.subTest(players=count):
                self.app.begin_round(["W" * 23 + str(index) for index in range(count)])
                self.root.update()
                self.assertEqual(self.count_faces(), 0)
                self.click("I'm ready")
                self.click("Reveal bottom cards")
                self.assertEqual(self.count_faces(), 2)
                self.click("Hide cards")
                self.assertEqual(self.count_faces(), 0)
                for _ in range(count - 1):
                    self.click("I'm ready")
                    self.click("Skip")
                self.click("I'm ready")
                self.assertEqual(self.count_faces(), 1)
                self.click("Draw deck")
                self.assertEqual(self.count_faces(), 2)
                self.click("Discard draw")
                self.assertEqual(self.count_faces(), 1)
                expected = {"Continue"} | {f"Seat {number}" for number in range(1, count + 1)}
                found = set()
                for button in widgets(self.root):
                    if isinstance(button, ttk.Button) and button["text"] in expected:
                        right = button.winfo_rootx() - self.root.winfo_rootx() + button.winfo_width()
                        self.assertTrue(button.winfo_ismapped())
                        self.assertLessEqual(right, self.root.winfo_width())
                        found.add(button["text"])
                self.assertEqual(found, expected)

    def test_graphical_round_scoring_restart_and_replay(self):
        """Complete a round through widgets, inspect scores, and start fresh."""
        self.app.begin_round(["S", "J"])
        self.root.update()
        for _ in range(2):
            self.click("I'm ready")
            self.click("Skip")
        self.click("I'm ready")
        before = inventory(self.app.game)
        self.click("Call Cambio")
        self.click("I'm ready")
        self.click("Take discard")
        self.click("Swap into hand")
        self.select_first_card()
        self.click("Continue")
        self.assertEqual(self.app.game["phase"], "finished")
        self.assertEqual(inventory(self.app.game), before)
        self.assertEqual(self.count_faces(), 9)
        self.assertEqual(len(game.load_history()[0]), 1)
        self.click("Play again")
        self.assertEqual(self.app.game["phase"], "setup")
        previous = self.app.game
        with patch.object(game.messagebox, "askyesno", return_value=False):
            self.click("Restart")
        self.assertIs(self.app.game, previous)
        with patch.object(game.messagebox, "askyesno", return_value=True):
            self.click("Restart")
        self.assertIsNot(self.app.game, previous)
        self.assertEqual(self.app.game["phase"], "setup")
        self.assertEqual(self.count_faces(), 0)

    def test_standalone_entry_point(self):
        """Open the copied script as __main__ with no companion project files."""
        target = Path(self.directory) / "fun_game.py"
        shutil.copyfile(Path(game.__file__), target)
        self.assertEqual(list(target.parent.iterdir()), [target])
        opened = []

        def close_after_mapping(root):
            """Briefly map the standalone window, then close it."""
            root.update()
            opened.append((root.title(), root.winfo_viewable()))
            root.destroy()

        with patch.object(tk.Tk, "mainloop", close_after_mapping):
            runpy.run_path(str(target), run_name="__main__")
        self.assertEqual(opened, [("Cambio", 1)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
