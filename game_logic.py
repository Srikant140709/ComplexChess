"""Core rules for the team's Cambio variant."""

import random


SUITS = ("Clubs", "Diamonds", "Hearts", "Spades")
RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
MAX_PLAYERS = (len(SUITS) * len(RANKS) + 1) // 4


def setup_game(player_count):
    """Shuffle, deal stable hand slots, and turn up the initial discard."""
    if not 2 <= player_count <= MAX_PLAYERS:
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
        if special_action(card) is None and any(hand):
            raise ValueError("Swap a regular draw for a card in your hand.")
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
