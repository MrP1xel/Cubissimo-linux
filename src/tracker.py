"""Suivi de l'état réel du cube malgré les coupures.

Constat (tests/partie_reelle.log) : quand le cube perd son alimentation, il redémarre avec un vieil
état mémorisé K, puis compte correctement. Son état absolu est donc faux après une coupure, mais les
différences entre deux lectures restent justes. Entre deux morceaux connus il manque seulement les
mouvements faits pendant l'extinction ; s'il y en a peu, on les déduit : le cube est résolu
si un petit nombre de mouvements manquants explique exactement une fin résolue.

Si le cube a beaucoup tourné avant le retour de la liaison (tests/partie_redemarrage.txt), son état ne dit plus d'où
il est reparti, ni même s'il s'est éteint. On suit alors toutes les explications possibles : une seule peut mener à
un cube résolu.
"""
from collections import defaultdict

import numpy as np

import cube

# Un état est une permutation p : la facette vue en i est celle qui se trouve en p[i] sur un cube résolu.
IDENTITY = tuple(range(54))


def mul(p, q):
    return tuple(p[i] for i in q)


def inv(p):
    r = [0] * 54
    for i, x in enumerate(p):
        r[x] = i
    return tuple(r)


def _moves():
    out = {}
    for face in cube.FACES:
        p = IDENTITY
        for suffix in ("", "2", "'"):
            p = mul(p, cube._TURNS[face])
            out[face + suffix] = p
    return out


MOVES = _moves()
_PIECES = defaultdict(list)
for _i, (_pos, _n) in enumerate(cube.STICKERS):
    _PIECES[_pos].append(_i)
_HOME = {(frozenset(cube.SOLVED[j] for j in ix), cube.SOLVED[i]): i for ix in _PIECES.values() for i in ix}


def to_perm(state):
    r = [0] * 54
    for ix in _PIECES.values():
        colors = frozenset(state[j] for j in ix)
        for i in ix:
            r[i] = _HOME[colors, state[i]]
    return tuple(r)


def to_state(p):
    return "".join(cube.SOLVED[i] for i in p)


def _layers(depth):
    """États à exactement 0, 1, … depth mouvements du cube résolu."""
    layers, seen = [[IDENTITY]], {IDENTITY}
    for _ in range(depth):
        new = []
        for p in layers[-1]:
            for m in MOVES.values():
                q = mul(p, m)
                if q not in seen:
                    seen.add(q)
                    new.append(q)
        layers.append(new)
    return layers


HALF = 3                      # mouvements perdus retrouvables : 2 × HALF au total
LAYERS = _layers(HALF)
_BALL = {p for layer in LAYERS for p in layer}
_ROWS = [np.array(layer, dtype=np.uint8) for layer in LAYERS]
_KEY = [min(ix) for ix in _PIECES.values() if len(ix) > 1]      # une facette par pièce suffit
_WEIGHTS = np.random.default_rng(1).integers(1, 2**63, (len(_KEY), 54), dtype=np.uint64)


def near(a, b):
    """b est-il à 6 mouvements ou moins de a ?"""
    d = mul(inv(a), b)
    return any(mul(d, p) in _BALL for p in _BALL)


def _hash(rows):
    out = np.zeros(len(rows), np.uint64)
    for w, i in zip(_WEIGHTS, _KEY):
        out += w[rows[:, i]]
    return out


def _products(known):
    """Tous les produits known[0]·X·known[1]·X…, avec HALF mouvements inconnus au plus en tout."""
    levels = [np.array([known[0]], np.uint8)] + [np.zeros((0, 54), np.uint8)] * HALF
    for k in known[1:]:
        k = np.array(k)
        levels = [np.concatenate([levels[w - a][:, _ROWS[a]].reshape(-1, 54) for a in range(w + 1)])[:, k]
                  for w in range(HALF + 1)]
    return np.concatenate(levels)


class Track:
    """Une explication possible des coupures : des morceaux connus, séparés par des trous."""

    MIN_MOVES = 8             # trop près d'une coupure, plusieurs explications seraient possibles

    def __init__(self, closed, anchor, doubt=0, wait=0):
        self.closed = closed
        self.anchor = anchor      # état annoncé au début du morceau en cours
        self.current = IDENTITY
        self.doubt = doubt        # 0 = l'explication la plus probable
        self.wait = self.MIN_MOVES if closed else wait      # mouvements à voir avant de conclure
        self.count = 0
        if closed:
            half = (len(closed) + 1) // 2
            # closed[0]·X·closed[1]·X … X = current⁻¹ ; on coupe le produit en deux moitiés comparables
            tail = [inv(p) for p in reversed(closed[half:])]
            self.left = np.sort(_hash(_products(closed[:half] + [IDENTITY])))
            self.right = _products([IDENTITY] + tail + [IDENTITY])

    def move(self, m):
        self.current = mul(self.current, m)
        self.count += 1

    def read(self, raw):
        self.current = mul(inv(self.anchor), raw)

    def solved(self):
        if self.count < self.wait:
            return False
        if not self.closed:
            return self.current == IDENTITY
        h = _hash(np.array(inv(self.current), np.uint8)[self.right])
        i = np.minimum(np.searchsorted(self.left, h), len(self.left) - 1)
        return bool((self.left[i] == h).any())


class Tracker:
    def __init__(self):
        self.last_raw = None      # dernier état annoncé par le cube, mouvements compris
        self.boot = None          # état que le cube recharge quand il redémarre
        self.restarts = []        # états déjà lus après un redémarrage, tous proches les uns des autres
        self.fresh = True         # la prochaine lecture est la première d'une connexion
        self.tracks = []          # explications possibles, la plus probable d'abord

    def calibrate(self, raw):
        """raw = état annoncé par le cube alors qu'il est réellement résolu."""
        self.tracks = [Track([], raw)]
        self.last_raw = raw

    @property
    def gaps(self):
        return len(self.tracks[0].closed) if self.tracks else 0

    def disconnected(self):
        self.fresh = True

    def move(self, name):
        if self.fresh or self.last_raw is None:
            return                # l'état lu juste après la connexion inclura ce mouvement
        m = MOVES[name]
        self.last_raw = mul(self.last_raw, m)
        for track in self.tracks:
            track.move(m)

    def read(self, state):
        raw = to_perm(state)
        if not self.tracks:                           # jamais calibré : on croit le cube
            self.calibrate(IDENTITY)
            self.boot = raw
        elif self.fresh and raw != self.last_raw:
            self._reconnected(raw)
        for track in self.tracks:
            track.read(raw)
        self.last_raw = raw
        self.fresh = False

    def _reconnected(self, raw):
        """Le cube a-t-il redémarré ? Si oui, un nouveau morceau commence après un trou."""
        at_boot, following = near(self.boot, raw), near(self.last_raw, raw)
        seen = any(near(k, raw) for k in self.restarts)
        if following and not at_boot and not seen:
            return
        self.restarts = [*self.restarts, raw][-4:]
        starts = list(dict.fromkeys([self.boot, IDENTITY]))
        first = next((k for k in starts if near(k, raw)), raw if seen else self.boot)
        ways = {first: 0}                             # point de départ du cube -> doute
        if not at_boot and (following or not seen):   # le cube a trop tourné pour en être sûr
            for start, doubt in [(k, 1) for k in starts] + [(raw, 2)]:
                ways.setdefault(start, doubt)
        tracks = []
        for t in self.tracks:
            tracks += [Track(t.closed + [t.current], start, doubt=t.doubt + doubt) for start, doubt in ways.items()]
            if len(ways) > 1:
                # Simple coupure de la liaison. Un cube redémarré sur l'état résolu ne doit pas arrêter le chrono.
                t.doubt += 1
                t.count, t.wait = 0, Track.MIN_MOVES if t.closed or near(IDENTITY, raw) else 0
                tracks.append(t)
        tracks.sort(key=lambda t: t.doubt)
        # Au-delà, les recherches ralentiraient l'application.
        self.tracks = tracks[:8 if len(tracks[0].closed) < 5 else 3]

    @property
    def state(self):
        """Meilleure estimation, exacte tant qu'aucun mouvement n'a été perdu."""
        p = IDENTITY
        for k in self.tracks[0].closed + [self.tracks[0].current]:
            p = mul(p, k)
        return to_state(p)

    def solved(self):
        return any(track.solved() for track in self.tracks)
