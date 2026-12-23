"""Suivi de l'état réel du cube malgré les coupures.

Constat (tests/partie_reelle.log) : quand le cube perd son alimentation, il redémarre avec un vieil
état mémorisé K, puis compte correctement. Son état absolu est donc faux après une coupure, mais les
différences entre deux lectures restent justes. Entre deux morceaux connus il manque seulement les
mouvements faits pendant l'extinction ; s'il y en a peu, on les déduit : le cube est résolu
si un petit nombre de mouvements manquants explique exactement une fin résolue.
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


class Tracker:
    MIN_MOVES = 8             # trop près d'une coupure, plusieurs explications seraient possibles

    def __init__(self):
        self.last_raw = None      # dernier état annoncé par le cube, mouvements compris
        self.boot = None          # état que le cube recharge quand il redémarre
        self.restarts = []        # états déjà lus après un redémarrage, tous proches les uns des autres
        self.fresh = True         # la prochaine lecture est la première d'une connexion
        self.calibrate(None)

    def calibrate(self, raw):
        """raw = état annoncé par le cube alors qu'il est réellement résolu."""
        self.closed = []          # morceaux connus, séparés par des trous
        self.anchor = raw         # état annoncé au début du morceau en cours
        self.prefix = IDENTITY    # mouvements du morceau en cours antérieurs à anchor
        self.current = IDENTITY
        self.count = 0
        self.left = self.right = None
        if raw is not None:
            self.last_raw = raw

    @property
    def gaps(self):
        return len(self.closed)

    def disconnected(self):
        self.fresh = True

    def move(self, name):
        if self.fresh or self.last_raw is None:
            return                # l'état lu juste après la connexion inclura ce mouvement
        m = MOVES[name]
        self.last_raw = mul(self.last_raw, m)
        self.current = mul(self.current, m)
        self.count += 1

    def read(self, state):
        raw = to_perm(state)
        if self.anchor is None:                       # jamais calibré : on croit le cube
            self.calibrate(IDENTITY)
            self.boot = raw
        elif self.fresh and raw != self.last_raw and (
                any(near(k, raw) for k in [self.boot, *self.restarts]) or not near(self.last_raw, raw)):
            # Proche de l'état de redémarrage : dans le doute, on suppose qu'il a redémarré.
            self._gap(raw)
        self.current = mul(self.prefix, mul(inv(self.anchor), raw))
        self.last_raw = raw
        self.fresh = False

    def _gap(self, raw):
        """Le cube a redémarré : on ouvre un nouveau morceau après un trou."""
        self.closed.append(self.current)
        self.restarts = [*self.restarts, raw][-4:]
        start = next((k for k in (self.boot, IDENTITY) if k is not None and near(k, raw)), raw)
        self.anchor, self.prefix, self.count = start, IDENTITY, 0
        half = (len(self.closed) + 1) // 2
        # closed[0]·X·closed[1]·X … X = current⁻¹ ; on coupe le produit en deux moitiés comparables
        left = _products(self.closed[:half] + [IDENTITY])
        tail = [inv(p) for p in reversed(self.closed[half:])]
        self.left = np.sort(_hash(left))
        self.right = _products([IDENTITY] + tail + [IDENTITY]) if tail else _products([IDENTITY, IDENTITY])

    @property
    def state(self):
        """Meilleure estimation, exacte tant qu'aucun mouvement n'a été perdu."""
        p = IDENTITY
        for k in self.closed + [self.current]:
            p = mul(p, k)
        return to_state(p)

    def solved(self):
        if not self.closed:
            return self.current == IDENTITY
        if self.count < self.MIN_MOVES:
            return False
        rows = np.array(inv(self.current), np.uint8)[self.right]
        h = _hash(rows)
        i = np.minimum(np.searchsorted(self.left, h), len(self.left) - 1)
        return bool((self.left[i] == h).any())
