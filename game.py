"""Three-player Dou Dizhu. Cards of the same rank are interchangeable."""
from collections import Counter
from itertools import combinations
import random
import secrets

RANKS = "3 4 5 6 7 8 9 10 J Q K A 2 SJ BJ".split()
DECK = list(range(13)) * 4 + [13, 14]


def moves(hand):
    """Yield (sorted rank tuple, kind, sequence length, top rank)."""
    counts = Counter(hand)
    for width, minimum, label in [(1, 5, "single"), (2, 3, "pair"), (3, 2, "triple"), (4, 99, "bomb")]:
        for start in sorted(counts):
            for end in range(start, 15):
                length = end - start + 1
                if counts[end] < width or (length > 1 and end >= 12):
                    break
                if length != 1 and length < minimum:
                    continue
                body = tuple(rank for rank in range(start, end + 1) for _ in range(width))
                kind = label if length == 1 else label + "_run"
                yield body, kind, length, end
                if width < 3:
                    continue
                wings = length if width == 3 else 2
                for size, suffix in [(1, "_single"), (2, "_pair")]:
                    pool = [rank for rank in sorted(counts) if not start <= rank <= end and counts[rank] >= size]
                    for extra in combinations(pool, wings):
                        cards = tuple(sorted(body + extra * size))
                        yield cards, kind + suffix, length, end
    if counts[13] and counts[14]:
        yield (13, 14), "rocket", 1, 14


def beats(move, previous):
    if previous is None:
        return True
    _, kind, length, high = move
    _, old, old_length, old_high = previous
    if kind == old:
        return length == old_length and high > old_high
    return kind == "rocket" or (kind == "bomb" and old != "rocket")


class Game:
    def __init__(self):
        self.tokens = []
        self.phase = "waiting"
        self.turn = self.landlord = self.previous = self.leader = self.winner = None
        self.hands = [[], [], []]
        self.bottom = []
        self.bid = self.calls = self.passes = self.bombs = 0
        self.history = []
        self.scores = [0, 0, 0]

    def join(self):
        if len(self.tokens) == 3:
            raise ValueError("room full")
        token = secrets.token_urlsafe(24)
        self.tokens.append(token)
        if len(self.tokens) == 3:
            self.deal()
        return len(self.tokens) - 1, token

    def deal(self):
        deck = DECK.copy()
        random.SystemRandom().shuffle(deck)
        self.hands = [sorted(deck[i:51:3]) for i in range(3)]
        self.bottom = sorted(deck[51:])
        self.phase = "bidding"
        self.turn = secrets.randbelow(3)
        self.bid = self.calls = 0
        self.landlord = None
        self.history.append({"event": "deal", "first": self.turn})

    def legal_plays(self, seat):
        return [m for m in moves(self.hands[seat]) if beats(m, self.previous)]

    def act(self, seat, data):
        if self.phase not in ("playing", "bidding") or self.turn != seat:
            raise ValueError("not your turn")
        if self.phase == "bidding":
            value = data.get("bid")
            if type(value) is not int or value not in [0, *range(self.bid + 1, 4)]:
                raise ValueError("bid 0 or a higher score up to 3")
            self.history.append({"seat": seat, "bid": value})
            self.calls += 1
            if value:
                self.bid, self.landlord = value, seat
            if value == 3 or self.calls == 3:
                if self.landlord is None:
                    self.deal()
                    return
                self.hands[self.landlord].extend(self.bottom)
                self.phase, self.turn = "playing", self.landlord
                return
        else:
            cards = data.get("cards")
            if not isinstance(cards, list) or len(cards) > 20 or any(c not in RANKS for c in cards):
                raise ValueError("cards must be a list of ranks")
            if not cards:
                if self.previous is None:
                    raise ValueError("leader cannot pass")
                self.passes += 1
                if self.passes == 2:
                    self.previous = None
            else:
                ranks = tuple(sorted(RANKS.index(c) for c in cards))
                move = next((m for m in self.legal_plays(seat) if m[0] == ranks), None)
                if move is None:
                    raise ValueError("illegal play")
                for rank in ranks:
                    self.hands[seat].remove(rank)
                self.previous, self.leader, self.passes = move, seat, 0
                self.bombs += move[1] in ("bomb", "rocket")
            self.history.append({"seat": seat, "cards": cards})
            if not self.hands[seat]:
                self.phase, self.winner, self.turn = "finished", seat, None
                unit = self.bid * 2 ** self.bombs * (1 if seat == self.landlord else -1)
                self.scores = [2 * unit if i == self.landlord else -unit for i in range(3)]
                return
        self.turn = (seat + 1) % 3

    def view(self, seat):
        def names(cards):
            return [RANKS[i] for i in sorted(cards)]
        actions = []
        if self.turn == seat:
            if self.phase == "bidding":
                actions = [{"bid": b} for b in [0, *range(self.bid + 1, 4)]]
            elif self.phase == "playing":
                actions = [{"cards": names(m[0])} for m in self.legal_plays(seat)]
                if self.previous:
                    actions.append({"cards": []})
        return dict(seat=seat, phase=self.phase, players=len(self.tokens), turn=self.turn,
                    hand=names(self.hands[seat]), counts=list(map(len, self.hands)),
                    landlord=self.landlord if self.phase in ("playing", "finished") else None,
                    bottom=names(self.bottom) if self.phase in ("playing", "finished") else [],
                    bid=self.bid, target=names(self.previous[0]) if self.previous else [],
                    winner=self.winner, scores=self.scores, history=self.history, legal_actions=actions)
