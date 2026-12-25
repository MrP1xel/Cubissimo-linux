import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
import cube
import scramble
import mix, solver
from session import Session, average, average_moves, best, export, fewest, fmt, medals, overall, points, points_text, ranked

def inverse(m): return m[0] + {"": "'", "'": "", "2": "2"}[m[1:]]

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.s = Session(self.tmp.name); self.s.set_connected(True)
        self.old = cube.SOLVED                         # état de redémarrage, loin de résolu
        for m in "D L2 B U' R F2 L D' B2 U R' F".split(): self.old = cube.apply_move(self.old, m)
        self.s.on_state(self.old, 0); self.s.on_state(cube.SOLVED, 0)
    def scramble(self, moves="R U F' L D' B".split()):
        for m in moves: self.s.on_move(m, 1)
        return [inverse(m) for m in reversed(moves)]

    def test_trace_reelle(self):
        """État lu + mouvements reçus == état suivant, sur des trames du vrai cube."""
        state, moves, checked = None, 0, 0
        for line in (Path(__file__).parent / "trace_reelle.txt").read_text().splitlines():
            kind, value = cube.parse(bytes.fromhex(line.split()[1]))
            if kind == cube.MSG_MOVE:
                for m in value: state = cube.apply_move(state, m); moves += 1
            else:
                if state: self.assertEqual(state, value); checked += 1
                state = value
        self.assertEqual(moves, 5); self.assertGreater(checked, 2)
    def test_groupes(self):
        for f in cube.FACES:
            s = cube.SOLVED
            for i in range(4): s = cube.apply_move(s, f); self.assertEqual(cube.is_solved(s), i == 3)
        for seq, order in (("R U R' U'", 6), ("R U", 105), ("F B' L D2", None)):
            s, n = cube.SOLVED, 0
            while True:
                for m in seq.split(): s = cube.apply_move(s, m)
                n += 1
                if cube.is_solved(s): break
            if order: self.assertEqual(n, order)
    def test_trames_invalides(self):
        for h in ("", "2a", "2a06010400360d0a", "2a06010c003d0d0a", "2a0601040035"):
            self.assertIsNone(cube.parse(bytes.fromhex(h)))
    def test_resolution(self):
        self.assertFalse(self.s.go()); self.s.calibrated = True; self.assertFalse(self.s.go())
        sol = self.scramble(); self.assertTrue(self.s.go(100))
        for i, m in enumerate(sol): self.assertTrue(self.s.running); self.s.on_move(m, 101 + i)
        self.assertFalse(self.s.running)
        r = Session(self.tmp.name).solves[-1]
        self.assertEqual((r["temps"], r["mouvements"], r["approximatif"], r["coupure"]), (6, 6, False, False))
    def test_coupure(self):
        self.s.calibrated = True; sol = self.scramble(); self.s.go(100); self.s.set_connected(False)
        self.assertTrue(self.s.running)
        st = self.s.state
        for m in sol[:-1]: st = cube.apply_move(st, m)
        self.s.set_connected(True); self.s.on_state(st, 110); self.assertTrue(self.s.running)
        self.s.on_move(sol[-1], 112)
        r = self.s.solves[-1]; self.assertEqual((r["temps"], r["approximatif"], r["coupure"]), (12, False, True))
    def test_fin_pendant_coupure(self):
        old = cube.SOLVED                              # état de redémarrage, loin de résolu
        for m in "D L2 B U' R F2 L D' B2 U R' F".split(): old = cube.apply_move(old, m)
        self.s = Session(self.tmp.name); self.s.set_connected(True); self.s.on_state(old, 0)
        self.s.on_state(cube.SOLVED, 0); self.s.calibrate()
        self.scramble(); self.s.go(100); self.s.set_connected(False)
        self.s.set_connected(True); self.s.on_state(cube.SOLVED, 120)
        self.assertTrue(self.s.solves[-1]["approximatif"]); self.assertEqual(self.s.solves[-1]["temps"], 20)
    def test_fin_manuelle(self):
        self.s.calibrated = True; self.scramble(); self.s.go(100); self.s.set_connected(False)
        self.s.finish(130.5)
        r = self.s.solves[-1]; self.assertEqual((r["temps"], r["manuel"], r["coupure"]), (30.5, True, True))
        self.assertFalse(self.s.running); self.assertFalse(self.s.calibrated)
        self.s.finish(140); self.assertEqual(len(self.s.solves), 1)
    def test_partie_reelle(self):
        """Rejoue une vraie partie à 8 redémarrages du cube (messages répétés n fois retirés)."""
        for boot in (True, False):
            with self.subTest(etat_de_redemarrage_connu=boot): self.replay(boot)
    def replay(self, boot):
        import re
        n = k = 0
        if boot: self.s = Session(self.tmp.name); self.s.set_connected(True)
        for line in (Path(__file__).parent / "partie_reelle.log").read_text().splitlines():
            if "fin manuelle" in line: break
            if "scan" in line: self.s.set_connected(False)
            if "ready" in line: n += 1; k = 0; self.s.set_connected(True)
            if line.endswith("GO"): self.s.go(0)
            if m := re.search(r"reçu 1 : (.*)", line):
                k += 1
                if k % n == 0: self.s.on_move(eval(m[1])[0], 1)
            if m := re.search(r"reçu 2 : (\w+)", line):
                self.s.on_state(m[1], 1)
                if n == 1 and m[1] == cube.SOLVED: self.s.calibrate()
        self.assertEqual(self.s.tracker.gaps, 7)    # la 8e coupure n'est vue qu'après la fin
        self.assertTrue(self.s.running)
    def test_redemarrage_du_cube(self):
        """Le cube perd un mouvement, recharge un vieil état, et la fin est quand même vue à temps."""
        old = cube.SOLVED
        for m in "D L2 B U' R F2 L D' B2 U R' F".split(): old = cube.apply_move(old, m)
        s = Session(self.tmp.name); s.set_connected(True); s.on_state(old, 0); s.on_state(cube.SOLVED, 0); s.calibrate()
        self.s = s; sol = self.scramble("R U F' L D' B R' U2 F D L' B' U R F' D".split())
        s.go(100)
        for m in sol[:4]: s.on_move(m, 101)
        s.set_connected(False); s.set_connected(True)      # sol[4] est perdu
        s.on_state(cube.apply_move(old, sol[5]), 110)
        for i, m in enumerate(sol[6:]): self.assertTrue(s.running); s.on_move(m, 111 + i)
        self.assertFalse(s.running)
        self.assertEqual((s.solves[-1]["temps"], s.solves[-1]["approximatif"], s.solves[-1]["coupure"]), (20, False, True))
    def test_redemarrage_puis_nombreux_mouvements(self):
        """Vraie partie : 9 mouvements entre le redémarrage du cube et le retour de la liaison."""
        lines = (Path(__file__).parent / "partie_redemarrage.txt").read_text().splitlines()
        game = dict(line.split(" ", 1) for line in lines if line[0] != "#")
        for first in (cube.SOLVED, self.old):          # l'état de redémarrage est connu, ou non
            self.s = Session(self.tmp.name); self.s.set_connected(True)
            self.s.on_state(first, 0); self.s.on_state(cube.SOLVED, 0); self.s.calibrate()
            self.scramble(game["melange"].split()); self.assertTrue(self.s.go(100))
            for m in game["avant"].split(): self.s.on_move(m, 101)
            self.s.set_connected(False); self.s.set_connected(True); self.s.on_state(game["etat"], 110)
            for m in game["apres"].split(): self.assertTrue(self.s.running); self.s.on_move(m, 120)
            self.assertFalse(self.s.running)
            r = self.s.solves[-1]; self.assertEqual((r["temps"], r["manuel"], r["approximatif"], r["coupure"]), (20, False, False, True))
    def test_longue_coupure_de_liaison(self):
        """Le cube ne s'est pas éteint : il a compté tous les mouvements."""
        for hidden in (9, 25, 40):
            self.s.calibrate(); sol = self.scramble(scramble.generate(40)); self.s.go(100); self.s.set_connected(False)
            st = self.s.state
            for m in sol[:hidden]: st = cube.apply_move(st, m)
            self.s.set_connected(True); self.s.on_state(st, 110)
            for m in sol[hidden:]: self.assertTrue(self.s.running); self.s.on_move(m, 111)
            # Terminé pendant la coupure : un cube redémarré sur l'état résolu donnerait la même lecture.
            self.assertEqual(self.s.running, hidden == 40); self.s.cancel()
    def test_plusieurs_longues_coupures(self):
        """À chaque fois : un mouvement perdu, puis 9 autres avant le retour de la liaison."""
        for cuts in (1, 2, 3):
            self.s.calibrate(); sol = self.scramble(scramble.generate(80)); self.s.go(100)
            st = self.s.state
            for i, m in enumerate(sol):
                self.assertTrue(self.s.running, (cuts, i))
                cut, step = divmod(i, 20)
                if cut < cuts and step >= 10:
                    if step == 10: self.s.set_connected(False); st = self.old; continue
                    st = cube.apply_move(st, m)
                    if step == 19: self.s.set_connected(True); self.s.on_state(st, 110)
                else: st = cube.apply_move(st, m); self.s.on_move(m, 111)
            self.assertFalse(self.s.running, cuts)
    def test_redemarrage_sur_etat_resolu(self):
        """Si le cube redémarre en se croyant résolu, le chrono ne doit pas s'arrêter."""
        self.s = Session(self.tmp.name); self.s.set_connected(True); self.s.on_state(cube.SOLVED, 0)
        self.s.calibrate(); self.scramble("R U F' L D' B R' U2 F D L' B'".split()); self.s.go(100)
        self.s.set_connected(False); self.s.set_connected(True); self.s.on_state(cube.SOLVED, 110)
        self.assertTrue(self.s.running)
    def test_melange(self):
        for _ in range(200):
            moves = scramble.generate()
            self.assertEqual(len(moves), 20)
            for a, b in zip(moves, moves[1:]): self.assertNotEqual(a[0], b[0])
            for a, b, c in zip(moves, moves[1:], moves[2:]):
                self.assertFalse(a[0] == c[0] and scramble.AXIS[a[0]] == scramble.AXIS[b[0]])
        s = scramble.Scramble(["R", "U2", "F'"]); st = cube.SOLVED; seen = []
        for m in ("R", "U", "U", "L", "L'", "F'"): st = cube.apply_move(st, m); s.follow(st); seen.append((s.done, s.off))
        self.assertEqual(seen, [(1, False), (1, False), (2, False), (2, True), (2, False), (3, False)])
    def test_distance(self):
        """Exacte jusqu'à 10 mouvements, jamais plus longue que le mélange, et longue pour un vrai mélange."""
        s = solver.Solver()
        self.assertEqual(s.counts, [1, 19, 262, 3502, 46741, 621649])      # nombres connus d'états à n mouvements
        for moves, d in (("", 0), ("R", 1), ("R L R", 2), ("R U R' U'", 4), ("R2 L2 U2 D2 F2 B2", 6),
                         ("U R2 F L' D B2 U' R", 8), ("U R2 F L' D B2 U' R F'", 9), ("U R2 F L' D B2 U' R F' L", 10)):
            self.assertEqual(s.distance(self.after(moves.split())), d, moves)
        loop = "R U R' U'".split() * 7                                     # 28 mouvements, mais l'ordre est 6
        self.assertEqual(s.distance(self.after(loop)), 4)
        superflip = "U R2 F B R B2 R U2 L B2 R U' D' R2 F R' L B2 U2 F2".split()   # à 20 mouvements, le maximum
        self.assertEqual(s.distance(self.after(superflip)), solver.FAR)
        for n in (11, 14, 20):
            for _ in range(3):
                state = self.after(scramble.generate(n)); d = s.distance(state, n); self.assertLessEqual(d, n)
                self.assertGreaterEqual(d, min(n, 11) - 3)
    def after(self, moves):
        state = cube.SOLVED
        for m in moves: state = cube.apply_move(state, m)
        return state
    def test_mouvements_effectifs(self):
        for moves, count in (("R R'", 0), ("R R", 1), ("R R R R", 0), ("R L R'", 1), ("R L R L", 2), ("R U R'", 3),
                             ("R U U' R'", 0), ("U D2 U2 D2", 1), ("R2 R", 1)):
            m, state = mix.Mix(), cube.SOLVED
            for x in moves.split(): state = cube.apply_move(state, x); m.follow(state, x)
            self.assertEqual(len(m.turns), count, moves)
    def test_score(self):
        self.assertEqual(mix.score(cube.SOLVED, 0, 0), 0)
        s = solver.Solver(); totals = {8: [], 12: [], 20: []}
        for n, out in totals.items():
            for _ in range(8): state = self.after(scramble.generate(n)); out.append(mix.score(state, s.distance(state, n), n))
        self.assertTrue(all(x <= 49 for x in totals[8]), totals)           # l'air mélangé, mais 8 mouvements suffisent
        self.assertTrue(all(x < 75 for x in totals[12]), totals)
        self.assertTrue(all(x >= 75 for x in totals[20]), totals)
        self.assertEqual(mix.score(self.after(scramble.generate(30)), 11, 30), 49)
    def test_verrou(self):
        """Débloqué à 75, rebloqué sous 70, et jamais sur une valeur provisoire ou périmée."""
        m, state = mix.Mix(), cube.SOLVED
        for x in "U R2 F L' D B2 U' R F' L D2 B' U R' F2 D' L B".split():
            state = cube.apply_move(state, x); self.assertTrue(m.follow(state, x)); self.assertFalse(m.unlocked)
            self.assertLess(m.score, 75)
        self.assertFalse(m.rate(cube.SOLVED, 17)); self.assertFalse(m.unlocked)
        self.assertTrue(m.rate(state, 17)); self.assertFalse(m.rate(state, 17))      # une seule animation
        real, values = mix.score, iter((74, 70, 69, 74, 75)); mix.score = lambda *_: next(values)
        try: seen = [(m.rate(state, 17), m.unlocked) for _ in range(5)]
        finally: mix.score = real
        self.assertEqual(seen, [(False, True), (False, True), (False, False), (False, False), (True, True)])
        m.follow(cube.apply_move(cube.apply_move(state, "R"), "U")); self.assertFalse(m.complete)   # vu après une coupure
        self.assertEqual(m.limit, mix.FAR)
        m.follow(cube.SOLVED); self.assertEqual((m.score, m.unlocked, m.turns), (0, False, []))
    def test_export(self):
        base = dict(date="2026-12-23T15:00:00", mouvements=60, approximatif=False, manuel=True, coupure=True)
        solves = [dict(base, temps=t) for t in (50.0, 40.12, 45.0, 60.0, 55.0)]
        solves[0]["penalite"], solves[1]["penalite"], solves[2]["session"] = "+2", "DNF", "Entraînement"
        path = Path(self.tmp.name) / "t.cub"; export(solves, "Aujourd'hui", path)
        d = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual((d["format"], d["version"], d["liste"]), ("chrono-cube", 1, "Aujourd'hui"))
        self.assertEqual(d["resume"], {"resolutions": 5, "meilleur": 45.0, "moyenne_5": 55.67, "moyenne_12": None})
        self.assertEqual([r["temps_final"] for r in d["resolutions"]], [52.0, "DNF", 45.0, 60.0, 55.0])
        self.assertEqual((d["resolutions"][1]["temps"], d["resolutions"][2]["session"]), (40.12, "Entraînement"))
        export([], "Hier", path); self.assertEqual(json.loads(path.read_text())["resolutions"], [])
    def test_annuler_et_stats(self):
        self.s.calibrated = True; self.scramble(); self.s.go(0); self.s.cancel()
        self.assertEqual(self.s.solves, []); self.assertIsNone(average([], 5)); self.assertIsNone(best([]))
        solves = [{"temps": t} for t in (10, 20, 30, 40, 99)]
        self.assertEqual(average(solves, 5), 30); self.assertEqual(best(solves)["temps"], 10)
        self.assertAlmostEqual(overall(solves), 199 / 5); self.assertIsNone(overall([])); self.assertIsNone(average(solves, 15))
        self.s.penalize(solves[0], "+2"); self.assertEqual(best(solves)["temps"], 10)
        self.s.penalize(solves[0], "DNF"); self.assertEqual(best(solves)["temps"], 20)
        self.assertAlmostEqual(average(solves, 5), (30 + 40 + 99) / 3)
        self.s.penalize(solves[1], "DNF"); self.assertEqual(fmt(average(solves, 5)), "DNF")
        self.s.penalize(solves[0], "DNF"); self.assertNotIn("penalite", solves[0])
        self.assertEqual([fmt(x) for x in (None, 9.5, 65.07)], ["–", "9,50", "1:05,07"])
    def test_moins_de_coups_et_classement(self):
        def s(t, m, **k): return dict(dict(temps=t, mouvements=m, approximatif=False, manuel=False, coupure=False), **k)
        unsure = [s(50, 5, coupure=True), s(50, 6, approximatif=True), s(50, 7, manuel=True), s(50, 8, penalite="DNF"), s(50, 0)]
        self.assertIsNone(fewest(unsure)); self.assertIsNone(fewest([]))
        a, b = s(50, 60), s(40, 60)
        self.assertIs(fewest([*unsure, a, b]), a)      # à égalité, la plus ancienne garde le record
        self.assertEqual(overall([unsure[3], a, b]), 45)                    # le DNF ne compte pas
        self.assertEqual(average_moves([*unsure, a, s(40, 63)]), 61.5); self.assertIsNone(average_moves(unsure))
        self.assertEqual(average_moves([s(9, 10), a, s(40, 63)], 2), 61.5); self.assertIsNone(average_moves([a], 5))
        self.assertEqual(ranked([unsure[3], a, b, unsure[0]]), [b, a, unsure[0], unsure[3]])
    def test_medailles_et_points(self):
        def s(t, m, **k): return dict(dict(temps=t, mouvements=m, approximatif=False, manuel=False, coupure=False), **k)
        a, b, c, d, x = s(30, 60), s(20, 60), s(50, 60), s(40, 60), s(5, 60, penalite="DNF")
        self.assertEqual(medals([a, b, c, d, x]), [b, a, d]); self.assertEqual(medals([x, a]), [a]); self.assertEqual(medals([]), [])
        self.assertEqual(points(s(60, 60, melange=100)), 500); self.assertEqual(points(s(60, 60, melange=80)), 400)
        self.assertEqual(points(s(28, 60, melange=100, penalite="+2")), 583)
        self.assertEqual([points(p) for p in (a, s(9, 9, melange=90, penalite="DNF"), s(9, 9, melange=90, coupure=True))], [None] * 3)
        self.assertEqual([points_text(p) for p in (s(60, 60, melange=80), a, x, s(9, 9, melange=90, coupure=True))], ["Score 400 · mélange 80 %", "Pas de score : mélange non noté", "Pas de score : DNF", "Pas de score : total de coups incertain"])
        self.s.calibrate(); back = self.scramble(); self.s.go(0, mix=82)
        for m in back: self.s.on_move(m, 30)
        self.assertEqual(self.s.last["melange"], 82)
    def test_synchronisation(self):
        def s(day, t, **k): return dict(dict(date=f"2026-12-{day}T10:00:00", temps=t, mouvements=60, approximatif=False, manuel=False, coupure=False), **k)
        a, b = Session(Path(self.tmp.name) / "a"), Session(Path(self.tmp.name) / "b")
        a.solves, b.solves = [s(20, 50.1), s(22, 40.0)], [s(21, 45.0), s(22, 40.0)]
        def swap():
            for _ in range(2): b.absorb(json.loads(json.dumps(a.document()))); a.absorb(json.loads(json.dumps(b.document())))
            self.assertEqual(a.solves, b.solves); return [x["temps"] for x in a.solves]
        mine = a.solves[0]
        self.assertEqual(swap(), [50.1, 45.0, 40.0])             # par date, la partie commune une seule fois
        self.assertIs(a.solves[0], mine)
        self.assertFalse(a.absorb(b.document()))
        a.penalize(a.solves[1], "+2"); swap(); self.assertEqual(b.solves[1]["penalite"], "+2")
        b.penalize(b.solves[1], "+2"); b.solves[1]["modifie"] += 5; swap()
        self.assertNotIn("penalite", a.solves[1])                # retrait plus récent que la pose
        b.delete(b.solves[0]); self.assertEqual(swap(), [45.0, 40.0])   # ne revient pas depuis l'autre appareil
        self.assertEqual([x["temps"] for x in Session(Path(self.tmp.name) / "a").solves], [45.0, 40.0])
        self.assertEqual(len(Session(Path(self.tmp.name) / "a").deleted), 1)
        for bad in ({}, {"format": "cubissimo-sync", "version": 2}):
            with self.assertRaises(ValueError): a.absorb(bad)
        self.assertEqual(len(a.solves), 2)

if __name__ == "__main__": unittest.main()
