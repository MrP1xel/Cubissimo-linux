import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
import cube
import scramble
from session import Session, average, best, export, fmt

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
        self.s.penalize(solves[0], "+2"); self.assertEqual(best(solves)["temps"], 10)
        self.s.penalize(solves[0], "DNF"); self.assertEqual(best(solves)["temps"], 20)
        self.assertAlmostEqual(average(solves, 5), (30 + 40 + 99) / 3)
        self.s.penalize(solves[1], "DNF"); self.assertEqual(fmt(average(solves, 5)), "DNF")
        self.s.penalize(solves[0], "DNF"); self.assertNotIn("penalite", solves[0])
        self.assertEqual([fmt(x) for x in (None, 9.5, 65.07)], ["–", "9,50", "1:05,07"])

if __name__ == "__main__": unittest.main()
