"""Distance estimée jusqu'au cube résolu.

Jusqu'à EXACT mouvements, la distance est exacte : on cherche un point commun entre les états proches du cube et
ceux proches du cube résolu. Au-delà, c'est la meilleure solution trouvée en deux phases (méthode de Kociemba).
Phase 1 : amener le cube dans le sous-groupe G1 = <U, D, R2, L2, F2, B2>. Phase 2 : le résoudre sans en sortir.
"""
from itertools import combinations

import numpy as np

import cube
from tracker import _KEY, _WEIGHTS, IDENTITY, MOVES, to_perm

FAR = 17            # un état aléatoire est à 17 mouvements ou plus : inutile de chercher au-delà
EXACT = 10
NODES = 100_000    # taille maximale d'une recherche de phase 1, pour répondre en une fraction de seconde
NAMES = [f + s for f in cube.FACES for s in ("", "2", "'")]
G1 = [i for i, m in enumerate(NAMES) if m[0] in "UD" or m[1:] == "2"]

# --- Pièces : facettes d'abord celle de référence, puis dans le sens horaire ------------------------------------

_FACE = [cube.FACES[i // 9] for i in range(54)]


def _pieces(size):
    places = {}
    for i, (position, _) in enumerate(cube.STICKERS):
        places.setdefault(position, []).append(i)
    out = []
    for position, facelets in places.items():
        if len(facelets) != size:
            continue
        facelets.sort(key=lambda i: "UDFBRL".index(_FACE[i]))       # référence : U ou D, sinon F ou B
        if size == 3:
            a, b, c = (cube.NORMALS[_FACE[i]] for i in facelets)
            turn = (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                    + a[2] * (b[0] * c[1] - b[1] * c[0]))
            if turn > 0:
                facelets[1:] = facelets[:0:-1]
        out.append(facelets)
    return np.array(sorted(out, key=lambda f: _FACE[f[0]] not in "UD"))      # la tranche du milieu en dernier


CORNERS, EDGES = _pieces(3), _pieces(2)


def _split(p, pieces):
    """Permutation de 54 facettes -> (pièce, orientation) à chaque emplacement."""
    shown = np.asarray(p)[pieces]
    home = np.zeros(54, int)
    home[pieces] = np.arange(len(pieces))[:, None]
    piece = home[shown[:, 0]]
    return piece, (shown == pieces[piece, 0][:, None]).argmax(1)


_CORNER_MOVES = [_split(MOVES[m], CORNERS) for m in NAMES]
_EDGE_MOVES = [_split(MOVES[m], EDGES) for m in NAMES]

# --- Coordonnées et tables --------------------------------------------------------------------------------------

_POW3, _POW2 = 3 ** np.arange(7), 2 ** np.arange(11)
_MASKS = np.array([sum(1 << i for i in c) for c in combinations(range(12), 4)])
_SLICE = np.zeros(4096, int)
_SLICE[_MASKS] = np.arange(495)
_BITS = 1 << np.arange(12)


def _digits(count, base, size):
    """Toutes les orientations possibles ; la dernière se déduit des autres."""
    d = np.arange(count)[:, None] // base ** np.arange(size - 1) % base
    return np.hstack([d, -d.sum(1, keepdims=True) % base])


def _rank(perms):
    """Numéro d'une permutation, ligne par ligne."""
    n = perms.shape[1]
    out = np.zeros(len(perms), int)
    for i in range(n):
        out = out * (n - i) + (perms[:, i + 1:] < perms[:, i:i + 1]).sum(1)
    return out


def _unrank(n):
    """Toutes les permutations de n éléments, dans l'ordre de _rank."""
    perms = np.zeros((1, 0), int)
    for size in range(1, n + 1):
        first = np.repeat(np.arange(size), len(perms))[:, None]
        rest = np.tile(perms, (size, 1))
        perms = np.hstack([first, rest + (rest >= first)])
    return perms


def _prune(a, b):
    """Nombre minimal de mouvements pour ramener à zéro deux coordonnées à la fois."""
    size = a.shape[1]
    table = np.full(len(a) * len(b), 99, np.uint8)
    front, depth = np.zeros(1, int), 0
    table[0] = 0
    while len(front):
        depth += 1
        x, y = front // len(b), front % len(b)
        near = np.concatenate([a[x, m] * len(b) + b[y, m] for m in range(size)])
        near = near[table[near] == 99]
        table[near] = depth
        front = np.flatnonzero(table == depth)
    return table


def _fingerprint(columns):
    """Empreinte de chaque état, donné par une colonne de facettes par pièce."""
    out = np.zeros(columns.shape[1], np.uint64)
    for w, column in zip(_WEIGHTS, columns):
        out += w[column]
    return out


class _Known:
    """Ensemble d'empreintes ; un filtre évite presque toutes les recherches dans le tableau trié."""

    def __init__(self, prints):
        self.sorted = np.sort(prints)
        self.filter = np.zeros(1 << 22, bool)
        self.filter[prints >> np.uint64(42)] = True

    def any(self, prints):
        prints = prints[self.filter[prints >> np.uint64(42)]]
        i = np.minimum(np.searchsorted(self.sorted, prints), len(self.sorted) - 1)
        return bool((self.sorted[i] == prints).any())


def _ball():
    """États à 5 mouvements ou moins du cube résolu, du plus proche au plus lointain, et leur nombre par distance."""
    moves = [np.array(MOVES[m]) for m in NAMES]
    layer = np.array([IDENTITY], np.uint8)
    rows, seen, counts = [layer[:, _KEY].T], _fingerprint(layer[:, _KEY].T), [1]
    for _ in range(EXACT // 2):
        layer = np.concatenate([layer[:, m] for m in moves])
        prints, first = np.unique(_fingerprint(layer[:, _KEY].T), return_index=True)
        new = ~np.isin(prints, seen)
        layer = layer[first[new]]
        seen = np.concatenate([seen, prints[new]])
        rows.append(layer[:, _KEY].T)
        counts.append(counts[-1] + len(layer))
    return np.concatenate(rows, 1), seen, counts


class Solver:
    def __init__(self):
        self.near, prints, self.counts = _ball()
        self.known = [_Known(prints[:n]) for n in self.counts]
        twists, flips, slices = _digits(2187, 3, 8), _digits(2048, 2, 12), (_MASKS[:, None] & _BITS) > 0
        self.solved_slice = _SLICE[_BITS[8:].sum()]
        self.twist = np.stack([(twists[:, p] + o)[:, :7] % 3 @ _POW3 for p, o in _CORNER_MOVES], 1)
        self.flip = np.stack([(flips[:, p] + o)[:, :11] % 2 @ _POW2 for p, o in _EDGE_MOVES], 1)
        # La tranche résolue porte le numéro 0, comme les autres coordonnées.
        moved = np.stack([_SLICE[slices[:, p] @ _BITS] for p, _ in _EDGE_MOVES], 1)
        self.renumber = np.arange(495)
        self.renumber[[0, self.solved_slice]] = self.solved_slice, 0
        self.slice = self.renumber[moved][self.renumber]
        self.twist_slice, self.flip_slice = _prune(self.twist, self.slice), _prune(self.flip, self.slice)
        eight, four = _unrank(8), _unrank(4)
        self.corners = np.stack([_rank(eight[:, _CORNER_MOVES[m][0]]) for m in G1], 1)
        self.edges = np.stack([_rank(eight[:, _EDGE_MOVES[m][0][:8]]) for m in G1], 1)
        self.middle = np.stack([_rank(four[:, _EDGE_MOVES[m][0][8:] - 8]) for m in G1], 1)
        self.corners_middle = _prune(self.corners, self.middle)
        self.edges_middle = _prune(self.edges, self.middle)

    def distance(self, state, limit=FAR):
        """Nombre de mouvements estimé pour résoudre un état de 54 caractères, au plus FAR.

        limit = longueur d'une solution déjà connue, par exemple le mélange fait à l'envers."""
        limit = min(limit, FAR)
        p = np.array(to_perm(state), np.uint8)
        for total in range(min(EXACT + 1, limit)):
            if self._within(p, total):
                return total
        return self._two_phases(p, limit) if limit > EXACT + 1 else limit

    def _within(self, p, total):
        """Le cube est-il à total mouvements du cube résolu, sachant qu'il n'est pas plus près ?"""
        half = total // 2
        start = self.counts[half - 1] if half else 0
        return self.known[total - half].any(_fingerprint(p[self.near[:, start:self.counts[half]]]))

    def _two_phases(self, p, best):
        (cp, co), (ep, eo) = _split(p, CORNERS), _split(p, EDGES)
        for length in range(FAR):
            paths = self._phase_1(co, eo, ep, length)
            if paths is None or best == EXACT + 1:
                break
            if not len(paths):
                continue
            c, e, m = self._enter(cp, ep, paths)
            need = np.maximum(self.corners_middle[c * 24 + m], self.edges_middle[e * 24 + m]).astype(int)
            for total in range(EXACT + 1, best):
                keep = length + need <= total
                left = np.full(keep.sum(), total - length)
                if len(left) and self._phase_2(c[keep], e[keep], m[keep], left):
                    best = total
                    break
        return best

    def _phase_1(self, co, eo, ep, length):
        """Toutes les suites de cette longueur qui entrent dans G1 au dernier mouvement, None s'il y en a trop."""
        t, f = np.array([co[:7] @ _POW3]), np.array([eo[:11] @ _POW2])
        s = self.renumber[_SLICE[[(ep >= 8) @ _BITS]]]
        paths = np.zeros((1, 0), np.int8)
        if max(self.twist_slice[t * 495 + s], self.flip_slice[f * 495 + s]) > length:
            return paths[:0]
        for left in range(length, 0, -1):
            if len(paths) > NODES:
                return None
            parts = []
            for m in range(18):
                ok = self._useful(paths, m)
                t2, f2, s2 = self.twist[t[ok], m], self.flip[f[ok], m], self.slice[s[ok], m]
                near = (self.twist_slice[t2 * 495 + s2] < left) & (self.flip_slice[f2 * 495 + s2] < left)
                rows = np.flatnonzero(ok)[near]
                parts.append((t2[near], f2[near], s2[near], np.hstack([paths[rows], np.full((len(rows), 1), m, np.int8)])))
            t, f, s, paths = (np.concatenate(x) for x in zip(*parts))
        # Finir par un mouvement de G1 reviendrait à y être entré plus tôt.
        return paths[~np.isin(paths[:, -1:], G1).any(1)]

    @staticmethod
    def _useful(paths, m):
        """Écarte deux mouvements de suite sur une même face, et l'un des deux ordres pour des faces opposées."""
        if not paths.shape[1]:
            return np.ones(len(paths), bool)
        last = paths[:, -1] // 3
        return (last != m // 3) & (last != m // 3 + 3)

    @staticmethod
    def _enter(cp, ep, paths):
        """Coordonnées de phase 2 après chacune des suites de mouvements."""
        n = len(paths)
        c, e = np.tile(cp, (n, 1)), np.tile(ep, (n, 1))
        corner_moves = np.array([p for p, _ in _CORNER_MOVES])
        edge_moves = np.array([p for p, _ in _EDGE_MOVES])
        for column in paths.T:
            c = np.take_along_axis(c, corner_moves[column], 1)
            e = np.take_along_axis(e, edge_moves[column], 1)
        return _rank(c), _rank(e[:, :8]), _rank(e[:, 8:] - 8)

    def _phase_2(self, c, e, m, left):
        """Un de ces états se résout-il avec les mouvements qui lui restent ?"""
        while len(c):
            if ((c == 0) & (e == 0) & (m == 0)).any():
                return True
            parts = []
            for i in range(len(G1)):
                c2, e2, m2 = self.corners[c, i], self.edges[e, i], self.middle[m, i]
                ok = np.maximum(self.corners_middle[c2 * 24 + m2], self.edges_middle[e2 * 24 + m2]) < left
                parts.append((c2[ok], e2[ok], m2[ok], left[ok] - 1))
            c, e, m, left = (np.concatenate(x) for x in zip(*parts))
        return False
