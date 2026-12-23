"""Mélange proposé, suivi en direct sur le cube."""
import random

import cube

AXIS = {"U": 0, "D": 0, "R": 1, "L": 1, "F": 2, "B": 2}


def generate(length=20):
    moves = []
    while len(moves) < length:
        face = random.choice(cube.FACES)
        if moves and moves[-1][0] == face:
            continue
        if len(moves) > 1 and moves[-2][0] == face and AXIS[moves[-1][0]] == AXIS[face]:
            continue                       # R L R se réduirait à deux mouvements
        moves.append(face + random.choice(("", "'", "2")))
    return moves


class Scramble:
    def __init__(self, moves=None):
        self.moves = moves or generate()
        self.done = 0                      # mouvements déjà faits
        self.off = False                   # le cube s'est écarté du mélange proposé
        self.states = [cube.SOLVED]
        self.halves = {}                   # état au milieu d'un demi-tour -> mouvements faits
        for i, move in enumerate(self.moves):
            if move.endswith("2"):
                for way in ("", "'"):
                    self.halves[cube.apply_move(self.states[-1], move[0] + way)] = i
            self.states.append(cube.apply_move(self.states[-1], move))

    def follow(self, state):
        if state in self.states:
            self.done, self.off = self.states.index(state), False
        elif state in self.halves:
            self.done, self.off = self.halves[state], False
        else:
            self.off = True
