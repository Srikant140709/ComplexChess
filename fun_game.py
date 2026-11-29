"""Standalone Tkinter Cambio game."""

# ENGR 102 | Lab 13 team project | Section: [section number]
# Assignment team ID: [team ID, if required]
# Instructor: [instructor name] | Submission date: [YYYY-MM-DD]
# Team members: Srikant [full name], JT [full name], Jason [full name]
# Coding attribution: Srikant developed the current game with Codex assistance.
# JT and Jason's independent code has not been integrated into this file.

import json
import random
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk


SUITS = ("Clubs", "Diamonds", "Hearts", "Spades")
RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
MAX_PLAYERS = 6


def setup_game(player_count):
    """Shuffle, deal stable hand slots, and turn up the initial discard."""
    if type(player_count) is not int or not 2 <= player_count <= MAX_PLAYERS:
        raise ValueError(f"Choose 2 to {MAX_PLAYERS} players.")
    deck = [(rank, suit) for suit in SUITS for rank in RANKS]
    deck.extend([("Joker", ""), ("Joker", "")])
    random.shuffle(deck)
    hands = [[deck.pop() for _ in range(4)] for _ in range(player_count)]
    return {
        "hands": hands,
        "deck": deck,
        "discard": [deck.pop()],
        "peek_available": [True] * player_count,
        "turn": 0,
        "caller": None,
        "remaining": None,
        "phase": "setup",
        "drawn": None,
        "source": None,
        "stick_open": False,
        "attempted": set(),
    }


def initial_peek(game, player):
    """Return the bottom row once, while all players are still setting up."""
    if game["phase"] != "setup" or not game["peek_available"][player]:
        raise ValueError("The initial peek is unavailable.")
    game["peek_available"][player] = False
    return tuple(game["hands"][player][2:4])


def start_play(game):
    """End setup, including any unused initial peeks."""
    if game["phase"] != "setup":
        raise ValueError("Play has already started.")
    game["phase"] = "start"


def _take_deck_card(game):
    """Recycle older discards if necessary, keeping the visible top card."""
    deck = game["deck"]
    discard = game["discard"]
    if not deck and len(discard) > 1:
        deck.extend(discard[:-1])
        del discard[:-1]
        random.shuffle(deck)
    if deck:
        return deck.pop()
    return None


def _card_at(game, player, slot):
    hand = game["hands"][player]
    if not 0 <= slot < len(hand) or hand[slot] is None:
        raise ValueError("Choose an occupied card slot.")
    return hand[slot]


def draw_card(game, source):
    """Draw once from the deck or take the visible discard for a swap."""
    if game["phase"] != "start":
        raise ValueError("Draw at the start of your turn.")
    if source == "deck":
        card = _take_deck_card(game)
    elif source == "discard":
        if not any(game["hands"][game["turn"]]):
            raise ValueError("You need a card to swap for the discard.")
        card = game["discard"].pop() if game["discard"] else None
    else:
        raise ValueError("Choose the deck or discard pile.")
    if card is None:
        raise ValueError("That pile has no available card.")
    game["drawn"] = card
    game["source"] = source
    game["phase"] = "drawn"
    return card


def special_action(card):
    """Return the special action granted by a card drawn from the deck."""
    rank, suit = card
    if rank in ("7", "8"):
        return "peek"
    if rank in ("9", "10"):
        return "spy"
    if rank in ("J", "Q"):
        return "blind switch"
    if rank == "K" and suit in ("Clubs", "Spades"):
        return "look & switch"
    return None


def _use_special(game, own_slot, opponent, other_slot, confirm_swap):
    action = special_action(game["drawn"])
    player = game["turn"]
    own_card = None
    other_card = None
    if action != "spy":
        own_card = _card_at(game, player, own_slot)
    if action != "peek":
        if opponent == player or not 0 <= opponent < len(game["hands"]):
            raise ValueError("Choose another player.")
        other_card = _card_at(game, opponent, other_slot)

    swap = action == "blind switch"
    if action == "look & switch":
        swap = confirm_swap(own_card, other_card)
    if swap:
        game["hands"][player][own_slot] = other_card
        game["hands"][opponent][other_slot] = own_card
    if action == "peek":
        return (own_card,)
    if action == "spy":
        return (other_card,)
    return ()


def play_drawn(game, replacement=None, targets=None, confirm_swap=None):
    """Swap or discard the drawn card, optionally resolving a special.

    Special targets are an own slot, opponent index, and opponent slot.
    The black king asks the active player to decide through confirm_swap.
    """
    if game["phase"] != "drawn":
        raise ValueError("Draw before playing a card.")
    card = game["drawn"]
    hand = game["hands"][game["turn"]]
    revealed = ()
    if replacement is not None:
        card = _card_at(game, game["turn"], replacement)
        hand[replacement] = game["drawn"]
    else:
        if game["source"] != "deck":
            raise ValueError("A card from the discard pile must be swapped.")
        if targets is not None:
            if special_action(card) is None:
                raise ValueError("This card has no special action.")
            revealed = _use_special(game, *targets, confirm_swap)

    game["discard"].append(card)
    game["drawn"] = None
    game["source"] = None
    game["stick_open"] = True
    game["attempted"].clear()
    game["phase"] = "discarded"
    return revealed


def add_penalty(game, player):
    """Deal one face-down penalty card at the end of the player's slots."""
    card = _take_deck_card(game)
    if card is None:
        return False
    game["hands"][player].append(card)
    return True


def stick_card(game, player, owner, slot, give_slot=None):
    """Resolve one claim against the current discard, by rank alone."""
    if not game["stick_open"] or player in game["attempted"]:
        raise ValueError("The current discard is unavailable to this player.")
    card = _card_at(game, owner, slot)
    gift = _card_at(game, player, give_slot) if player != owner else None
    game["attempted"].add(player)
    if card[0] != game["discard"][-1][0]:
        return "penalty" if add_penalty(game, player) else "no penalty card available"
    game["hands"][owner][slot] = gift
    if gift is not None:
        game["hands"][player][give_slot] = None
    game["discard"].append(card)
    game["stick_open"] = False
    return "matched"


def call_cambio(game):
    """Skip the caller's turn and start the other players' final turns."""
    if game["phase"] != "start" or game["caller"] is not None:
        raise ValueError("Cambio is available at the start of a turn, once per round.")
    game["caller"] = game["turn"]
    game["remaining"] = len(game["hands"]) - 1
    game["turn"] = (game["turn"] + 1) % len(game["hands"])


def finish_turn(game):
    """Advance play or end the round after the last final turn."""
    if game["phase"] == "start":
        can_draw = game["deck"] or len(game["discard"]) > 1
        can_take_discard = game["discard"] and any(game["hands"][game["turn"]])
        if can_draw or can_take_discard:
            raise ValueError("Play a card before ending the turn.")
    elif game["phase"] != "discarded":
        raise ValueError("Finish the current move before ending the turn.")
    game["stick_open"] = False
    if game["remaining"] is not None:
        game["remaining"] -= 1
        if game["remaining"] == 0:
            game["phase"] = "finished"
            return
    game["turn"] = (game["turn"] + 1) % len(game["hands"])
    game["phase"] = "start"


def card_points(card):
    """Return the agreed scoring value for one card."""
    rank, suit = card
    if rank == "Joker":
        return 0
    if rank == "A":
        return 1
    if rank == "K" and suit in ("Hearts", "Diamonds"):
        return -1
    if rank in ("J", "Q", "K"):
        return 10
    return int(rank)


def round_result(game):
    """Return scores and winner indices after revealing all hands."""
    if game["phase"] != "finished":
        raise ValueError("Finish the round before revealing scores.")
    values = [
        sorted(card_points(card) for card in hand if card is not None)
        for hand in game["hands"]
    ]
    scores = [sum(hand) for hand in values]
    contenders = [player for player, total in enumerate(scores) if total == min(scores)]
    if len(contenders) > 1 and game["caller"] in contenders:
        contenders.remove(game["caller"])
    # The supplied example places Joker and Ace ahead of a red king.
    # Compare red kings after jokers and aces, independently of scoring.
    tie_order = (0, 1, -1, 2, 3, 4, 5, 6, 7, 8, 9, 10)
    tiebreaks = {
        player: sorted(tie_order.index(value) for value in values[player])
        for player in contenders
    }
    lowest = min(tiebreaks.values())
    winners = [player for player in contenders if tiebreaks[player] == lowest]
    return scores, winners


def save_result(names, scores, winners, path=None):
    """Append one completed round to a local JSON Lines score history."""
    if path is None:
        path = Path.home() / "cambio_scores.jsonl"
    result = {
        "scores": dict(zip(names, scores)),
        "winners": [names[player] for player in winners],
    }
    line = (json.dumps(result, ensure_ascii=False) + "\n").encode("utf-8")
    with Path(path).open("a+b") as history:
        if history.tell():
            history.seek(-1, 2)
            if history.read(1) != b"\n":
                history.write(b"\n")
        history.write(line)


def load_history(path=None):
    """Return valid scores and a count of skipped history records."""
    path = Path.home() / "cambio_scores.jsonl" if path is None else Path(path)
    records = []
    skipped = 0
    try:
        with path.open("rb") as history:
            for line in history:
                try:
                    record = json.loads(line)
                    scores = record["scores"]
                    winners = record["winners"]
                    if (
                        not isinstance(scores, dict) or not scores
                        or any(type(score) is not int for score in scores.values())
                        or not isinstance(winners, list) or not winners
                        or any(not isinstance(name, str) or name not in scores for name in winners)
                    ):
                        raise ValueError("Invalid score record")
                    # JSON permits escaped surrogates that Tk cannot display.
                    for name in scores:
                        name.encode("utf-8")
                except (ValueError, TypeError, KeyError, RecursionError):
                    skipped += 1
                else:
                    records.append(record)
    except FileNotFoundError:
        pass
    return records, skipped


TABLE = "#102e27"
PANEL = "#194237"
GOLD = "#e8bf72"
CREAM = "#fbefd8"
BURGUNDY = "#76283e"
GREEN = "#acd2bf"
INK = "#232923"
SUIT_SYMBOLS = {"Clubs": "♣", "Diamonds": "♦", "Hearts": "♥", "Spades": "♠"}


class CambioApp:
    """Render one public or private screen at a time on a shared computer."""

    def __init__(self, root):
        self.root = root
        self.game = None
        self.names = []
        root.title("Cambio")
        root.geometry(f"{min(1080, root.winfo_screenwidth() - 50)}x{min(780, root.winfo_screenheight() - 85)}")
        root.minsize(780, 540)
        root.configure(bg=TABLE)
        root.protocol("WM_DELETE_WINDOW", self.quit)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("Table.TButton", background=GOLD, foreground=INK, padding=(13, 8),
                        font=("Segoe UI", 10, "bold"), borderwidth=0)
        style.map("Table.TButton", background=[("disabled", PANEL), ("active", CREAM)],
                  foreground=[("disabled", GREEN)])
        self.menu()

    def label(self, parent, text, size=12, color=CREAM, bold=False):
        """Create a label that uses its surface's background."""
        return tk.Label(parent, text=text, bg=parent["bg"], fg=color,
                        font=("Segoe UI", size, "bold" if bold else "normal"),
                        justify="left", anchor="w")

    def button(self, parent, text, command, enabled=True):
        """Create a themed action with optional disabled state."""
        button = ttk.Button(parent, text=text, command=command, style="Table.TButton")
        if not enabled:
            button.state(["disabled"])
        return button

    def page(self, title, subtitle=""):
        """Replace the previous screen so private faces cannot remain underneath."""
        self.root.focus_set()
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.root.unbind(event)
        for widget in self.root.winfo_children():
            widget.destroy()
        shell = tk.Frame(self.root, bg=TABLE, padx=24, pady=15)
        shell.pack(fill="both", expand=True)
        footer = tk.Frame(shell, bg=TABLE)
        footer.pack(side="bottom", fill="x")
        self.button(footer, "Quit", self.quit).pack(side="right")
        if self.game is not None and self.game["phase"] != "finished":
            self.button(footer, "Restart", self.restart).pack(side="right", padx=8)
        heading = self.label(shell, title, 27, GOLD, True)
        heading.configure(wraplength=690)
        heading.pack(anchor="w")
        if subtitle:
            description = self.label(shell, subtitle, 11, GREEN)
            description.configure(wraplength=690)
            description.pack(anchor="w", pady=(0, 9))
        return shell

    def scroll_body(self, parent):
        """Provide room for six players and any extra penalty slots."""
        shell = tk.Frame(parent, bg=TABLE)
        shell.pack(fill="both", expand=True, pady=8)
        canvas = tk.Canvas(shell, bg=TABLE, highlightthickness=0)
        bar = ttk.Scrollbar(shell, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        body = tk.Frame(canvas, bg=TABLE)
        window = canvas.create_window((0, 0), window=body, anchor="nw")
        body.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window, width=event.width))
        # Windows and macOS use wheel deltas. X11 sends button events.
        self.root.bind("<MouseWheel>", lambda event: canvas.yview_scroll(-1 if event.delta > 0 else 1, "units"))
        self.root.bind("<Button-4>", lambda _event: canvas.yview_scroll(-1, "units"))
        self.root.bind("<Button-5>", lambda _event: canvas.yview_scroll(1, "units"))
        return body

    def menu(self):
        """Show the main menu."""
        self.game = None
        view = self.page("CAMBIO", "Local pass-and-play · 2–6 players")
        for text, command in (("New game", self.setup), ("Rules", self.rules), ("Game history", self.history)):
            self.button(view, text, command).pack(anchor="w", pady=7, ipadx=12)

    def rules(self):
        """Show in-game instructions."""
        view = self.page("Rules")
        body = self.scroll_body(view)
        sections = {
            "Setup": "Each player may privately peek at their two bottom cards once.",
            "Your turn": "Draw from the deck and swap or discard the draw. A card taken from the discard pile must be swapped into your hand.",
            "Powers": "Discard a deck draw to use its power: 7/8 peek at yours, 9/10 spy on theirs, J/Q blind swap, black K look at both and choose whether to swap.",
            "Sticking": "After a discard, any player can claim a matching rank. A wrong claim adds a hidden card. On a correct opponent claim, give them one of your own cards.",
            "Penalties": "Use Report penalty on the active player's turn to assess a two-hands penalty.",
            "Cambio": "Call before drawing. Every other player takes one last turn. Lowest score wins and a tied non-caller beats the caller.",
            "Points": "Joker 0, ace 1, 2–10 face value, J/Q/black K 10, red K −1.",
        }
        for heading, text in sections.items():
            self.label(body, heading, 14, GOLD, True).pack(anchor="w", pady=(8, 0))
            line = self.label(body, text)
            line.configure(wraplength=615)
            line.pack(anchor="w")
        self.button(view, "Main menu", self.menu).pack(side="bottom", anchor="w")

    def setup(self):
        """Collect a player count and unique names."""
        view = self.page("New game", "Choose 2–6 players. Leave a name blank to use its default.")
        count = tk.StringVar(value="3")
        selector = ttk.Combobox(view, textvariable=count, values=tuple(range(2, 7)), state="readonly", width=5)
        selector.pack(anchor="w", pady=6)
        fields = tk.Frame(view, bg=TABLE)
        fields.pack(anchor="w")
        entries = [tk.StringVar() for _ in range(MAX_PLAYERS)]
        status = self.label(view, "", color=GOLD)

        def show_fields(_event=None):
            """Update the visible name fields for the selected player count."""
            for widget in fields.winfo_children():
                widget.destroy()
            for player in range(int(count.get())):
                self.label(fields, f"Player {player + 1}").grid(row=player, column=0, sticky="w", pady=3)
                ttk.Entry(fields, textvariable=entries[player], width=27).grid(row=player, column=1, padx=12)
            status.configure(text="")

        def begin():
            """Validate the entered names before dealing a new round."""
            names = [entries[i].get().strip() or f"Player {i + 1}" for i in range(int(count.get()))]
            if len({name.casefold() for name in names}) != len(names):
                status.configure(text="Each player needs a unique name.")
            elif any(len(name) > 24 for name in names):
                status.configure(text="Use names of 24 characters or fewer.")
            else:
                self.begin_round(names)

        selector.bind("<<ComboboxSelected>>", show_fields)
        show_fields()
        status.pack(anchor="w")
        self.button(view, "Deal cards", begin).pack(anchor="w", pady=6)
        self.button(view, "Main menu", self.menu).pack(anchor="w")

    def begin_round(self, names):
        """Deal a fresh round and begin the initial private handoffs."""
        self.names = names
        self.game = setup_game(len(names))
        self.initial_handoff(0)

    def handoff(self, player, ready):
        """Use an empty screen while players exchange the computer."""
        view = self.page("Pass the computer", f"Hand the computer to {self.names[player]}.")
        self.button(view, "I'm ready", ready).pack(anchor="w", pady=16)

    def initial_handoff(self, player):
        """Offer each initial peek before the first turn."""
        if player == len(self.names):
            start_play(self.game)
            self.turn_handoff()
        else:
            self.handoff(player, lambda: self.initial_offer(player))

    def initial_offer(self, player):
        """Let the seated player accept or skip the setup peek."""
        view = self.page("Initial peek", self.names[player])
        advance = lambda: self.initial_handoff(player + 1)
        self.button(view, "Reveal bottom cards",
                    lambda: self.private_cards("Your bottom cards", initial_peek(self.game, player), advance)).pack(anchor="w", pady=6)
        self.button(view, "Skip", advance).pack(anchor="w")

    def card(self, parent, face=None, slot=None, command=None, empty=False):
        """Draw a cream face, burgundy back, or vacant slot on a Canvas."""
        widget = tk.Canvas(parent, width=48, height=64, bg=parent["bg"], highlightthickness=0,
                           takefocus=bool(command), cursor="hand2" if command else "")
        fill = PANEL if empty else CREAM if face else BURGUNDY
        widget.create_rectangle(2, 2, 46, 62, fill=fill, outline=GOLD, width=1)
        if face:
            rank, suit = face
            color = BURGUNDY if suit in ("Diamonds", "Hearts") else INK
            widget.create_text(24, 20, text=rank, fill=color,
                               font=("Segoe UI", 9 if rank == "Joker" else 13, "bold"))
            widget.create_text(24, 42, text=SUIT_SYMBOLS.get(suit, "★"), fill=color,
                               font=("Segoe UI Symbol", 16))
        elif not empty:
            widget.create_rectangle(7, 7, 41, 57, outline=GOLD)
            widget.create_text(24, 28, text="◇", fill=GOLD, font=("Segoe UI Symbol", 15))
            if slot is not None:
                widget.create_text(24, 47, text=slot + 1, fill=CREAM, font=("Segoe UI", 8))
        if command:
            for event in ("<Button-1>", "<Return>", "<space>"):
                widget.bind(event, lambda _event: command())
        return widget

    def private_cards(self, title, cards, done, alternative=None):
        """Show only the explicitly authorized faces, then discard the screen."""
        view = self.page(title, "Only the current player should look.")
        row = tk.Frame(view, bg=TABLE)
        row.pack(anchor="w", pady=10)
        for card in cards:
            self.card(row, face=card).pack(side="left", padx=6)
        self.button(view, "Hide cards" if alternative is None else "Keep both in place", done).pack(anchor="w", pady=5)
        if alternative is not None:
            self.button(view, "Swap cards", alternative).pack(anchor="w", pady=5)

    def table(self, view, reveal=False):
        """Render the piles and stable hand slots without revealing faces during play."""
        game = self.game
        row = tk.Frame(view, bg=TABLE)
        row.pack(fill="x")
        for text, face, empty in (
            (f"Deck · {len(game['deck'])}", None, not game["deck"]),
            ("Discard", game["discard"][-1] if game["discard"] else None, not game["discard"]),
        ):
            pile = tk.Frame(row, bg=TABLE)
            pile.pack(side="left", padx=(0, 16))
            self.label(pile, text, 10, GREEN).pack(anchor="w")
            self.card(pile, face=face, empty=empty).pack(anchor="w")
        if game["phase"] == "drawn":
            drawn = tk.Frame(row, bg=TABLE)
            drawn.pack(side="left")
            self.label(drawn, "Your draw", 10, GOLD).pack(anchor="w")
            self.card(drawn, face=game["drawn"]).pack(anchor="w")
        body = self.scroll_body(view)
        for column in range(3):
            body.columnconfigure(column, weight=1, uniform="player")
        for player, hand in enumerate(game["hands"]):
            panel = tk.Frame(body, bg=PANEL, padx=8, pady=5)
            panel.grid(row=player // 3, column=player % 3, sticky="nsew", padx=4, pady=4)
            marker = "  ·  Turn" if not reveal and player == game["turn"] else ""
            name = self.label(panel, f"{player + 1}. {self.names[player]}{marker}", 10, GOLD, True)
            name.configure(wraplength=192)
            name.pack(anchor="w")
            cards = tk.Frame(panel, bg=PANEL)
            cards.pack(anchor="w")
            for slot, card in enumerate(hand):
                column = slot % 2 if slot < 4 else 2 + (slot - 4) % 2
                row_index = slot // 2 if slot < 4 else (slot - 4) // 2
                self.card(cards, face=card if reveal else None, slot=slot, empty=card is None).grid(
                    row=row_index, column=column, padx=1, pady=1)

    def turn_handoff(self):
        """Hide the board before handing control to the active player."""
        self.handoff(self.game["turn"], self.turn_screen)

    def turn_screen(self, notice=""):
        """Show only actions valid for the current turn phase."""
        game = self.game
        player = game["turn"]
        final = "" if game["remaining"] is None else f"Final turns left: {game['remaining']}"
        view = self.page(f"{self.names[player]}'s turn", "  ·  ".join(filter(None, (final, notice))))
        controls = tk.Frame(view, bg=TABLE)
        controls.pack(fill="x", pady=6)
        if game["phase"] == "start":
            deck = bool(game["deck"] or len(game["discard"]) > 1)
            discard = bool(game["discard"] and any(game["hands"][player]))
            actions = [
                ("Draw deck", lambda: self.draw("deck"), deck),
                ("Take discard", lambda: self.draw("discard"), discard),
                ("Call Cambio", self.cambio, game["caller"] is None),
                ("Report penalty", self.penalty, deck),
            ]
            if not (deck or discard):
                actions.append(("Pass", self.end_turn, True))
        else:
            from_deck = game["source"] == "deck"
            action = special_action(game["drawn"]) if from_deck else None
            own = bool(any(game["hands"][player]))
            others = bool(self.opponents(player))
            special = action and (action == "spy" or own) and (action == "peek" or others)
            actions = [
                ("Swap into hand", lambda: self.pick_card("Swap into which slot?", [player], self.swap, self.turn_screen), own),
                ("Discard draw", self.discard_draw, from_deck),
                (action.title() if action else "Special action", lambda: self.begin_special(action), bool(special)),
            ]
        for text, command, enabled in actions:
            self.button(controls, text, command, enabled).pack(side="left", padx=(0, 5))
        self.table(view)

    def draw(self, source):
        """Draw and refresh the active player's private turn screen."""
        draw_card(self.game, source)
        self.turn_screen()

    def cambio(self):
        """Call Cambio and tell the next player why their turn is final."""
        caller = self.names[self.game["turn"]]
        call_cambio(self.game)
        self.handoff(self.game["turn"], lambda: self.turn_screen(f"{caller} called Cambio."))

    def penalty(self):
        """Record a manually reported two-hands penalty."""
        if messagebox.askyesno("Penalty", "Give the current player one hidden penalty card?", parent=self.root):
            add_penalty(self.game, self.game["turn"])
            self.turn_screen("Penalty card dealt.")

    def opponents(self, player):
        """Return opponents who have a card that can be selected."""
        return [owner for owner, hand in enumerate(self.game["hands"]) if owner != player and any(hand)]

    def pick_card(self, title, owners, selected, back):
        """Select a hidden card by owner and slot, with no private faces displayed."""
        view = self.page(title, "Choose a face-down card by its slot number.")
        self.button(view, "Back", back).pack(anchor="w")
        body = self.scroll_body(view)
        for owner in owners:
            self.label(body, self.names[owner], 12, GOLD, True).pack(anchor="w")
            row = tk.Frame(body, bg=TABLE)
            row.pack(anchor="w", pady=(0, 5))
            for slot, card in enumerate(self.game["hands"][owner]):
                if card is not None:
                    column = slot % 2 if slot < 4 else 2 + (slot - 4) % 2
                    row_index = slot // 2 if slot < 4 else (slot - 4) // 2
                    self.card(row, slot=slot, command=lambda owner=owner, slot=slot: selected(owner, slot)).grid(
                        row=row_index, column=column, padx=2, pady=2)
                elif slot < 4:
                    self.card(row, empty=True).grid(row=slot // 2, column=slot % 2, padx=2, pady=2)

    def swap(self, _owner, slot):
        """Replace the selected card and open the public stick window."""
        play_drawn(self.game, replacement=slot)
        self.stick_window()

    def discard_draw(self):
        """Discard a deck draw without using its optional power."""
        play_drawn(self.game)
        self.stick_window()

    def begin_special(self, action):
        """Collect the appropriate own and opponent slots for a power."""
        player = self.game["turn"]
        if action == "spy":
            self.pick_card("Spy on which card?", self.opponents(player),
                           lambda owner, slot: self.resolve_special(action, None, owner, slot), self.turn_screen)
        else:
            self.pick_card("Choose one of your cards", [player],
                           lambda _owner, slot: self.special_own(action, slot), self.turn_screen)

    def special_own(self, action, own_slot):
        """Complete a peek or ask for the second card of a two-card power."""
        if action == "peek":
            self.resolve_special(action, own_slot, None, None)
        else:
            self.pick_card("Choose an opponent's card", self.opponents(self.game["turn"]),
                           lambda owner, slot: self.resolve_special(action, own_slot, owner, slot),
                           lambda: self.begin_special(action))

    def resolve_special(self, action, own_slot, owner, slot):
        """Resolve the selected power and isolate any private reveal."""
        targets = (own_slot, owner, slot)
        if action == "look & switch":
            own = _card_at(self.game, self.game["turn"], own_slot)
            other = _card_at(self.game, owner, slot)

            def finish(swap):
                """Apply the player's private choice and open public sticking."""
                play_drawn(self.game, targets=targets, confirm_swap=lambda _own, _other: swap)
                self.stick_window()

            self.private_cards("Your card · Their card", (own, other),
                               lambda: finish(False), lambda: finish(True))
        else:
            cards = play_drawn(self.game, targets=targets)
            if cards:
                self.private_cards("Private reveal", cards, self.stick_window)
            else:
                self.stick_window("Blind swap completed.")

    def stick_window(self, notice=""):
        """Offer any seated player a claim before ending this discard window."""
        game = self.game
        view = self.page("Stick window", notice or "Claim a matching rank, or continue to the next turn.")
        controls = tk.Frame(view, bg=TABLE)
        controls.pack(fill="x", pady=5)
        for player in range(len(self.names)):
            enabled = game["stick_open"] and player not in game["attempted"] and any(game["hands"][player])
            self.button(controls, f"Seat {player + 1}", lambda player=player: self.claim(player), enabled).grid(
                row=player // 3, column=player % 3, padx=4, pady=3, sticky="ew")
        self.button(controls, "Continue", self.end_turn).grid(row=0, column=3, rowspan=2, padx=12)
        self.table(view)

    def claim(self, player):
        """Ask the claimant which player's card matches the discard."""
        self.pick_card(f"{self.names[player]} · Choose a card to stick",
                       [player] + self.opponents(player),
                       lambda owner, slot: self.claim_target(player, owner, slot), self.stick_window)

    def claim_target(self, player, owner, slot):
        """Collect the transfer slot before an opponent-card attempt."""
        if player == owner:
            self.resolve_claim(player, owner, slot)
        else:
            self.pick_card("Choose a card to give if the rank matches", [player],
                           lambda _owner, gift: self.resolve_claim(player, owner, slot, gift),
                           lambda: self.claim(player))

    def resolve_claim(self, player, owner, slot, gift=None):
        """Report the claim without disclosing the rank of a wrong guess."""
        result = stick_card(self.game, player, owner, slot, gift)
        notices = {
            "matched": "Matched. This stick window is closed.",
            "penalty": "Wrong rank. A hidden penalty card was dealt.",
            "no penalty card available": "Wrong rank. No penalty card was available.",
        }
        self.stick_window(f"{self.names[player]} · {notices[result]}")

    def end_turn(self):
        """Advance play or finalize the score once after the last turn."""
        finish_turn(self.game)
        if self.game["phase"] == "finished":
            self.results()
        else:
            self.turn_handoff()

    def results(self):
        """Save scores once and reveal all hands on the final screen."""
        scores, winners = round_result(self.game)
        names = ", ".join(self.names[player] for player in winners)
        view = self.page(("Winner · " if len(winners) == 1 else "Shared win · ") + names)
        totals = "  ·  ".join(f"{name}: {score}" for name, score in zip(self.names, scores))
        score_label = self.label(view, totals, 12, GREEN)
        score_label.configure(wraplength=620)
        score_label.pack(anchor="w")
        try:
            save_result(self.names, scores, winners)
        except OSError:
            self.label(view, "Could not save this round to local history.", color=GOLD).pack(anchor="w")
        controls = tk.Frame(view, bg=TABLE)
        controls.pack(anchor="w", pady=7)
        self.button(controls, "Play again", lambda: self.begin_round(self.names)).pack(side="left", padx=(0, 7))
        self.button(controls, "Main menu", self.menu).pack(side="left")
        self.table(view, reveal=True)

    def history(self):
        """Show valid previous scores, with a message for unavailable data."""
        view = self.page("Game history")
        self.button(view, "Main menu", self.menu).pack(anchor="w", pady=8)
        body = self.scroll_body(view)
        try:
            records, skipped = load_history()
        except OSError:
            self.label(body, "The history file could not be read.", color=GOLD).pack(anchor="w")
            return
        if not records:
            self.label(body, "No saved rounds yet.").pack(anchor="w")
        if skipped:
            self.label(body, f"Skipped {skipped} unreadable history entries.", color=GOLD).pack(anchor="w")
        for record in reversed(records):
            panel = tk.Frame(body, bg=PANEL, padx=12, pady=6)
            panel.pack(fill="x", pady=3)
            winner = "Winner: " + ", ".join(record["winners"])
            self.label(panel, winner, 12, GOLD, True).pack(anchor="w")
            for name, score in record["scores"].items():
                self.label(panel, f"{name}: {score}", 11).pack(anchor="w")

    def restart(self):
        """Confirm before throwing away an unfinished round."""
        if messagebox.askyesno("Restart", "Discard this round and deal again?", parent=self.root):
            self.begin_round(self.names)

    def quit(self):
        """Close the application, confirming during an unfinished round."""
        active = self.game is not None and self.game["phase"] != "finished"
        if not active or messagebox.askyesno("Quit", "Quit this unfinished round?", parent=self.root):
            self.root.destroy()


def main():
    """Launch the standalone desktop game."""
    root = tk.Tk()
    CambioApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
