"""Logique du chrono, indépendante du Bluetooth et de l'interface."""
import json
import math
import os
import time
from datetime import datetime
from pathlib import Path

import sync
from tracker import IDENTITY, Tracker

DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "chrono-cube"


class Session:
    def __init__(self, folder=DATA):
        self.file = Path(folder) / "temps.json"
        self.tracker = Tracker()
        self.known = False         # l'état du cube a été lu au moins une fois
        self.connected = False
        self.calibrated = False    # l'utilisateur a confirmé « mon cube est résolu »
        self.started = None        # instant du GO
        self.moves = 0
        self.dropped = False       # une coupure a eu lieu pendant la résolution
        self.elapsed = 0.0
        self.name = None           # session personnelle où ranger les prochains temps
        self.last = None           # dernier résultat enregistré
        self.mix = None            # score de mélange au départ
        self.on_change = lambda: None    # prévenu quand le joueur ajoute, pénalise ou supprime un temps
        self.solves = json.loads(self.file.read_text()) if self.file.exists() else []
        # Parties supprimées ici : les autres appareils doivent l'apprendre au lieu de les renvoyer.
        self.deleted_file = self.file.with_name("supprimes.json")
        self.deleted = json.loads(self.deleted_file.read_text()) if self.deleted_file.exists() else {}

    @property
    def state(self):
        return self.tracker.state if self.known else None

    def calibrate(self):
        """Le cube vient de confirmer sa remise à zéro : il est résolu."""
        self.tracker.calibrate(IDENTITY)
        self.calibrated = True

    @property
    def running(self):
        return self.started is not None

    @property
    def can_go(self):
        return (self.connected and self.calibrated and not self.running
                and self.known and not self.tracker.solved())

    def go(self, now=None, mix=None):
        if not self.can_go:
            return False
        self.started = time.monotonic() if now is None else now
        self.moves, self.dropped, self.last, self.mix = 0, False, None, mix
        return True

    def cancel(self):
        self.started, self.elapsed = None, 0.0

    def set_connected(self, connected):
        if self.running and not connected:
            self.dropped = True
        if not connected:
            self.tracker.disconnected()
        self.connected = connected

    def on_move(self, move, now):
        if not self.known:
            return
        self.tracker.move(move)
        if self.running:
            self.moves += 1
            self._check(now, exact=True)

    def on_state(self, state, now):
        """Rattrape les mouvements manqués ; le suivi décide si l'état annoncé est crédible."""
        self.tracker.read(state)
        self.known = True
        self._check(now, exact=False)

    def _check(self, now, exact):
        if not self.running or not self.tracker.solved():
            return
        # Résolu vu par relecture et non par un mouvement : le vrai temps est un peu plus court.
        self._record(now, approximate=not exact)

    def finish(self, now=None):
        """Arrêt manuel : le joueur affirme que le cube est résolu, même si le cube s'est perdu."""
        if self.running:
            self.calibrated = False     # l'état du cube est à réapprendre
            self._record(time.monotonic() if now is None else now, manual=True)

    def _record(self, now, approximate=False, manual=False):
        self.elapsed = int((now - self.started) * 100 + 1e-6) / 100   # au centième, comme à l'écran
        self.started = None
        self.last = {"date": datetime.now().isoformat(timespec="seconds"),
                     "temps": self.elapsed, "mouvements": self.moves,
                     "approximatif": approximate, "manuel": manual, "coupure": self.dropped}
        if self.name:
            self.last["session"] = self.name
        if self.mix is not None:
            self.last["melange"] = self.mix
        self.solves.append(self.last)
        self._save()
        self.on_change()

    def delete(self, solve):
        self.solves = [s for s in self.solves if s is not solve]
        self.deleted[sync.key(solve)] = _millis()
        self._save()
        self.on_change()

    def absorb(self, document):
        """Ajoute les temps d'un autre appareil. Rend vrai si la liste a changé."""
        solves, deleted = sync.merge(self.solves, self.deleted, document)
        changed = solves != self.solves
        if changed or deleted != self.deleted:
            self.solves, self.deleted = solves, deleted
            self._save()
        return changed

    def document(self):
        return sync.document(self.solves, self.deleted)

    def penalize(self, solve, penalty):
        """Pose « +2 » ou « DNF », ou retire la pénalité si elle y est déjà."""
        if solve.get("penalite") == penalty:
            del solve["penalite"]
        else:
            solve["penalite"] = penalty
        solve["modifie"] = _millis()
        self._save()
        self.on_change()

    def _save(self):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        if self.deleted:
            _write(self.deleted_file, self.deleted)
        _write(self.file, self.solves)


def _millis():
    return int(time.time() * 1000)


def _write(file, data):
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    tmp.replace(file)


def value(solve):
    """Temps retenu, pénalité comprise ; infini pour un DNF."""
    penalty = solve.get("penalite")
    return math.inf if penalty == "DNF" else solve["temps"] + (2 if penalty == "+2" else 0)


def best(solves):
    solve = min(solves, key=value, default=None)
    return solve if solve and value(solve) < math.inf else None


def ranked(solves):
    """Du meilleur au plus mauvais temps, les DNF à la fin ; à égalité, le plus ancien d'abord."""
    return sorted(solves, key=value)


def countable(solves):
    """Résolutions dont le nombre de mouvements est complet : aucun manqué pendant une coupure ou à la fin."""
    return [s for s in solves if value(s) < math.inf and s["mouvements"]
            and not (s["coupure"] or s["approximatif"] or s.get("manuel"))]


def points(solve):
    """Score sur 1000 : moitié temps, moitié mouvements, puis multiplié par le mélange. None s'il manque une donnée."""
    if "melange" not in solve or not countable([solve]):
        return None
    speed, thrift = 60 / (60 + value(solve)), 60 / (60 + solve["mouvements"])
    return int(500 * (speed + thrift) * solve["melange"] / 100 + .5)


def points_text(solve):
    """Le score et le mélange, ou la raison pour laquelle il n'y a pas de score."""
    score = points(solve)
    if score is not None:
        return f"Score {score} · mélange {solve['melange']} %"
    if value(solve) == math.inf:
        return "Pas de score : DNF"
    return "Pas de score : " + ("mélange non noté" if "melange" not in solve else "total de coups incertain")


def medals(solves):
    """Les trois meilleurs temps, du premier au troisième."""
    return [s for s in ranked(solves)[:3] if value(s) < math.inf]


def fewest(solves):
    """Résolution avec le moins de mouvements ; à égalité, la plus ancienne garde le record."""
    return min(countable(solves), key=lambda s: s["mouvements"], default=None)


def overall(solves):
    """Moyenne de tous les temps, sans les DNF."""
    times = [value(s) for s in solves if value(s) < math.inf]
    return sum(times) / len(times) if times else None


def average_moves(solves, n=None):
    """Moyenne des mouvements, de toutes les parties ou des n dernières, sans celles au total incertain."""
    if n and len(solves) < n:
        return None
    moves = [s["mouvements"] for s in countable(solves[-n:] if n else solves)]
    return sum(moves) / len(moves) if moves else None


def average(solves, n):
    """Moyenne façon WCA : sans le meilleur ni le pire des n derniers temps."""
    times = sorted(value(s) for s in solves[-n:])
    return sum(times[1:-1]) / (n - 2) if len(times) == n else None


def export(solves, name, path):
    """Écrit les temps dans un fichier .cub, qui est du JSON lisible par n'importe quel programme."""
    def plain(seconds):           # le JSON ne connaît pas l'infini
        return "DNF" if seconds == math.inf else None if seconds is None else round(seconds, 2)
    record = best(solves)
    data = {
        "format": "chrono-cube", "version": 1,
        "exporte_le": datetime.now().isoformat(timespec="seconds"), "liste": name,
        "resume": {"resolutions": len(solves), "meilleur": plain(value(record)) if record else None,
                   "moyenne_5": plain(average(solves, 5)), "moyenne_12": plain(average(solves, 12))},
        "resolutions": [{"numero": i, "date": s["date"], "temps": s["temps"], "penalite": s.get("penalite"),
                         "temps_final": plain(value(s)), "mouvements": s["mouvements"],
                         "mouvements_incomplets": s["coupure"], "temps_approximatif": s["approximatif"],
                         "arret_manuel": s.get("manuel", False), "session": s.get("session")}
                        for i, s in enumerate(solves, 1)]}
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def fmt(seconds):
    if seconds is None:
        return "–"
    if seconds == math.inf:
        return "DNF"
    cents = int(seconds * 100 + 1e-6)
    minutes, cents = divmod(cents, 6000)
    text = f"{cents // 100:02d},{cents % 100:02d}" if minutes else f"{cents // 100},{cents % 100:02d}"
    return f"{minutes}:{text}" if minutes else text
