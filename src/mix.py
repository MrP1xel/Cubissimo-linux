"""Score de mélange, de 0 à 100, et verrou du chrono."""
import logging
import threading

import cube
from scramble import AXIS

log = logging.getLogger("cube.mix")
UNLOCK, RELOCK = 75, 70       # l'écart évite que le bouton clignote quand le score oscille autour du seuil
ORANGE = 50                   # en dessous, le mélange est insuffisant
SHORT = 12                    # solution trop courte : le score reste dans le rouge
FAR = 17                      # distance d'un état aléatoire
TURNS = 18                    # mouvements effectifs attendus
# Valeurs moyennes d'un état aléatoire : pièces déplacées, facettes et paires qui ne sont pas à leur couleur.
DISPLACED, WRONG, BROKEN = 18, 54 - 14, 72 - 12

_PIECES = {}
for _i, (_position, _) in enumerate(cube.STICKERS):
    _PIECES.setdefault(_position, []).append(_i)
_PIECES = [p for p in _PIECES.values() if len(p) > 1]
_PAIRS = [(f * 9 + r * 3 + c, f * 9 + r * 3 + c + step) for f in range(6) for r in range(3) for c in range(3)
          for step, inside in ((1, c < 2), (3, r < 2)) if inside]


def disorder(state):
    """Désordre visuel, de 0 (résolu) à 1 (comme un état aléatoire)."""
    displaced = sum({state[i] for i in p} != {cube.SOLVED[i] for i in p} for p in _PIECES)
    wrong = sum(a != b for a, b in zip(state, cube.SOLVED))
    broken = sum(state[a] != state[b] for a, b in _PAIRS)
    return (min(1, displaced / DISPLACED) + min(1, wrong / WRONG) + min(1, broken / BROKEN)) / 3


def score(state, distance, turns):
    # Les mouvements situés sous SHORT ne rapportent rien : c'est au-delà que le mélange devient difficile.
    far = min(1, max(0, (distance - SHORT + 1) / (FAR - SHORT + 1)))
    total = int(40 * disorder(state) + 40 * far + 20 * min(1, turns / TURNS) + 1e-9)
    return min(total, ORANGE - 1) if distance < SHORT else total


class Mix:
    """Suit le mélange depuis le dernier cube résolu. Le chrono se débloque seulement sur une distance calculée."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.state = cube.SOLVED
        self.turns = []               # mouvements effectifs : [face, quarts de tour]
        self.complete = True          # tous les mouvements ont été vus
        self.distance = self.score = 0
        self.unlocked = False

    @property
    def limit(self):
        """Le mélange fait à l'envers est une solution, si tous ses mouvements sont connus."""
        return min(FAR, len(self.turns)) if self.complete else FAR

    def _turn(self, move):
        """Ajoute un mouvement : les inverses s'annulent, les rotations d'une même face fusionnent."""
        quarters = {"": 1, "2": 2, "'": 3}[move[1:]]
        for i in range(len(self.turns) - 1, -1, -1):
            face, done = self.turns[i]
            if face == move[0]:
                if (done + quarters) % 4:
                    self.turns[i][1] = (done + quarters) % 4
                else:
                    del self.turns[i]
                return
            if AXIS[face] != AXIS[move[0]]:
                break                 # deux faces opposées se croisent sans effet, les autres non
        self.turns.append([move[0], quarters])

    def follow(self, state, move=None):
        """Nouvel état du cube. Renvoie True s'il faut recalculer la distance."""
        if state == self.state:
            return False
        if state == cube.SOLVED:
            self.reset()
            return False
        if move and cube.apply_move(self.state, move) == state:
            self._turn(move)
        else:
            self.complete = False     # mouvements faits pendant une coupure
        self.state = state
        # En attendant le calcul : un mouvement change la distance de 1 au plus, et rien ne se débloque.
        self.distance = min(self.distance + 1, self.limit)
        self.score = self._score()
        if not self.unlocked:
            self.score = min(self.score, UNLOCK - 1)
        return True

    def _score(self):
        return score(self.state, self.distance, max(len(self.turns), self.distance))

    def rate(self, state, distance):
        """Distance calculée. Renvoie True si le chrono vient de se débloquer."""
        if state != self.state:
            return False              # le cube a tourné depuis
        before = self.unlocked
        self.distance = distance
        self.score = self._score()
        self.unlocked = self.score >= (RELOCK if before else UNLOCK)
        return self.unlocked and not before


class Estimator(threading.Thread):
    """Calcule les distances dans son propre fil ; seul le dernier état demandé compte."""

    def __init__(self, emit):
        super().__init__(daemon=True)
        self.emit = emit              # emit(état, distance), appelé depuis ce fil
        self.wanted = None
        self.ready = threading.Condition()

    def ask(self, state, limit):
        with self.ready:
            self.wanted = state, limit
            self.ready.notify()

    def run(self):
        try:
            from solver import Solver     # ses tables prennent une ou deux secondes
            solver = Solver()
        except Exception:
            log.exception("solveur indisponible")
            solver = None
        while True:
            with self.ready:
                self.ready.wait_for(lambda: self.wanted)
                (state, limit), self.wanted = self.wanted, None
            try:
                distance = solver.distance(state, limit) if solver else limit
            except Exception:         # sans réponse, le chrono resterait bloqué
                log.exception("distance de %s", state)
                distance = limit
            log.info("distance estimée : %s", distance)
            self.emit(state, distance)
