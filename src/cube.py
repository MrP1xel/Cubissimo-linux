"""Modèle du cube et protocole Rubik's Connected / GoCube (sans Bluetooth ni interface)."""

FACES = "URFDLB"                      # ordre des 54 facettes : 9 par face, ligne par ligne
SOLVED = "".join(f * 9 for f in FACES)
NORMALS = {"U": (0, 1, 0), "R": (1, 0, 0), "F": (0, 0, 1),
           "D": (0, -1, 0), "L": (-1, 0, 0), "B": (0, 0, -1)}

# --- Géométrie -------------------------------------------------------------

def _position(face, row, col):
    a, b = col - 1, 1 - row
    return {"U": (a, 1, -b), "R": (1, b, -a), "F": (a, b, 1),
            "D": (a, -1, b), "L": (-1, b, a), "B": (-a, b, -1)}[face]


STICKERS = [(_position(f, i // 3, i % 3), NORMALS[f]) for f in FACES for i in range(9)]
_INDEX = {s: i for i, s in enumerate(STICKERS)}


def _rotate(v, n):
    """Quart de tour horaire de v, vu depuis l'extérieur de la face de normale n."""
    dot = sum(a * b for a, b in zip(v, n))
    cross = (n[1] * v[2] - n[2] * v[1], n[2] * v[0] - n[0] * v[2], n[0] * v[1] - n[1] * v[0])
    return tuple(a * dot - c for a, c in zip(n, cross))


def _turn(face):
    n = NORMALS[face]
    source = list(range(54))
    for i, (pos, normal) in enumerate(STICKERS):
        if sum(a * b for a, b in zip(pos, n)) == 1:
            source[_INDEX[_rotate(pos, n), _rotate(normal, n)]] = i
    return source


_TURNS = {f: _turn(f) for f in FACES}


def apply_move(state, move):
    """Applique « R », « R' » ou « R2 » à un état de 54 caractères."""
    for _ in range({"": 1, "2": 2, "'": 3}[move[1:]]):
        state = "".join(state[i] for i in _TURNS[move[0]])
    return state


def is_solved(state):
    return state == SOLVED


# --- Protocole -------------------------------------------------------------

SERVICE = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
WRITE = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
NOTIFY = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"
CMD_BATTERY, CMD_STATE, CMD_RESET = 50, 51, 53
MSG_MOVE, MSG_STATE, MSG_BATTERY = 1, 2, 5

_CODES = "BFUDRL"                     # couleur n° i du cube = bleu, vert, blanc, jaune, rouge, orange
_RING = (0, 1, 2, 5, 8, 7, 6, 3)      # les 8 facettes autour du centre, sens horaire
_OFFSET = (0, 0, 6, 2, 0, 0)          # facette de départ de l'anneau, par face


def parse(data):
    """Décode une notification : (type, valeur), ou None si elle est invalide."""
    data = bytes(data)
    if len(data) < 6 or data[0] != 0x2A or data[-2:] != b"\r\n" or data[1] != len(data) - 2:
        return None
    if sum(data[:-3]) & 0xFF != data[-3]:
        return None
    kind, body = data[2], data[3:-3]
    if kind == MSG_MOVE:
        if len(body) % 2 or any(c > 11 for c in body[::2]):
            return None
        return kind, [_CODES[c >> 1] + ("'" if c & 1 else "") for c in body[::2]]
    if kind == MSG_STATE:
        if len(body) < 54 or any(c > 5 for c in body[:54]):
            return None
        state = [""] * 54
        for a, face in enumerate(_CODES):
            base = FACES.index(face) * 9
            state[base + 4] = _CODES[body[a * 9]]
            for i in range(8):
                state[base + _RING[(i + _OFFSET[a]) % 8]] = _CODES[body[a * 9 + i + 1]]
        if any(state.count(f) != 9 for f in FACES):
            return None
        return kind, "".join(state)
    if kind == MSG_BATTERY and body:
        return kind, body[0]
    return kind, body
