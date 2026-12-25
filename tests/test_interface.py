"""Pilote la vraie fenêtre avec un cube simulé. Avec un dossier en argument, y enregistre des captures."""
import json, sys, tempfile, traceback
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
import cubissimo as c, cube, sync
from cloud import CloudError, Offline
from scramble import Scramble
from session import Session
from gi.repository import Adw, Gdk, GLib, Gtk

out = sys.argv[1] if len(sys.argv) > 1 else None
tmp = Path(tempfile.mkdtemp())
now, hier = datetime.now(), datetime.now() - timedelta(days=1)
def solve(t, m, d=now, **k): return dict(date=d.isoformat(timespec="seconds"), temps=t, mouvements=m, approximatif=False, manuel=False, coupure=False, **k)
(tmp / "temps.json").write_text(json.dumps([solve(70.5, 80, hier)] + [solve(t, m) for t, m in
    ((61.2, 88), (58.31, 71), (55.4, 69), (49.05, 62), (52.8, 66), (41.87, 55), (47.3, 61))]))
class FakeCloud:
    """Un compte sans réseau, avec déjà un temps venu d'un autre appareil."""
    available, email, mode, photo = True, None, None, None
    name = property(lambda self: self.email and "Joueur Essai")
    def load_profile(self):
        self.photo = tmp / "photo.png"; Gdk.MemoryTexture.new(64, 64, Gdk.MemoryFormat.R8G8B8, GLib.Bytes.new(bytes((46, 125, 50)) * 4096), 192).save_to_png(str(self.photo))
    data = sync.document([solve(66.6, 77, now - timedelta(hours=1), session="Tablette")], {})
    def sign_in(self, proof, nonce): self.email = proof
    def sign_out(self): self.email = self.photo = None
    def exchange(self, solves, deleted):
        if self.mode: raise Offline("Pas de connexion à internet")
        self.data = sync.document(*sync.merge(solves, deleted, self.data)); return self.data

SP, resets, code = Gdk.KEY_space, [], 1

def texts(widget):
    """Tous les textes affichés dans un élément, dans l'ordre."""
    found, child = [widget.get_label()] if isinstance(widget, Gtk.Label) else [], widget.get_first_child()
    while child:
        found += texts(child)
        child = child.get_next_sibling()
    return found

def steps(a):
    s = Session(tmp); w = c.Window(a, s, lambda: resets.append(1), FakeCloud()); w.present(); ev = w.on_event
    space = lambda: (w.on_key(None, SP), w.on_key_released(None, SP))[0]
    def shot(name):
        if out:
            p = Gtk.WidgetPaintable(widget=w); sn = Gtk.Snapshot(); p.snapshot(sn, w.get_width(), w.get_height())
            w.get_renderer().render_texture(sn.to_node(), None).save_to_png(f"{out}/{name}.png")
    yield 300
    space(); assert not s.can_go and not s.running
    ev("status", "ready", 0); ev("battery", 82, 0); ev("state", cube.apply_move(cube.SOLVED, "R"), 0)
    yield 400
    shot("1_accueil"); w.on_solved(); assert w.waiting_reset and resets == [1]
    ev("state", cube.SOLVED, 0); space(); assert s.calibrated and not s.running
    moves = "U R2 F L' D B2 U' R F' L D2 B' U R' F2 D' L B R2 U'".split()
    w.scramble = Scramble(moves)
    def turn(text, t=0):
        for m in text.split(): ev("move", m, t)
    def mix():                                              # attend le vrai calcul de distance
        turn(" ".join(moves))
        for _ in range(100):
            if w.mix.unlocked: break
            yield 100
        assert w.can_start and w.main_button.get_sensitive() and w.check.get_reveal_child()
    def unmix(t): turn(" ".join(m[0] + {"": "'", "'": "", "2": "2"}[m[1:]] for m in reversed(moves)), t)
    assert w.mix.score == 0 and w.percent.get_label() == "0 %" and not w.main_button.get_sensitive()
    turn("U R R F L' D")
    assert w.scramble.done == 5 and not w.scramble.off
    yield 1500
    assert w.mix.distance == 5 and 0 < w.mix.score < 50 and "rouge" in w.verdict.get_css_classes()
    space(); assert s.can_go and not s.running and not w.can_start and "Continue à mélanger" in w.state_label.get_label()
    shot("2_melange"); turn("B2 U' R F' L D2 B'")
    yield 900
    assert 50 <= w.mix.score < 75 and not w.can_start and "orange" in w.verdict.get_css_classes(); shot("2_orange")
    turn("B D2 L' F R' U B2 D' L F' R2 U'"); assert w.mix.score == 0
    yield from mix()
    assert w.ring.get_visible(); yield 200
    shot("2_anneau"); yield 900
    assert not w.ring.get_visible() and "vert" in w.verdict.get_css_classes(); shot("2_pret")
    turn("U"); yield 700
    assert w.can_start and not w.ring.get_visible(); turn("U'")     # toujours au-dessus du seuil : pas de nouvelle animation
    yield 700
    n = len(s.solves); assert space() and s.running
    ev("move", "D'", 0); ev("status", "scan", 0); assert not w.can_start and not w.check.get_reveal_child()
    assert w.on_key(None, SP) and not s.running and w.on_key(None, SP) and not s.running   # touche maintenue
    w.on_key_released(None, SP)
    assert len(s.solves) == n + 1 and w.need_reset and not s.can_go and resets == [1]
    ev("status", "ready", 0); assert resets == [1, 1] and w.waiting_reset
    ev("state", cube.SOLVED, 0); assert s.calibrated and not w.need_reset
    s.delete(s.solves[-1]); w.refresh_times()
    assert w.on_key(None, Gdk.KEY_2) and s.solves[-1]["penalite"] == "+2" and w.stats[0][1].get_label() == "41,87"
    assert w.on_key(None, Gdk.KEY_d) and s.solves[-1]["penalite"] == "DNF"
    w.penalize("DNF"); assert "penalite" not in s.solves[-1]
    w.export_to(str(tmp / "essai"), w.view, w.visible_solves())
    d = json.loads((tmp / "essai.cub").read_text()); assert len(d["resolutions"]) == 7 and d["resume"]["meilleur"] == 41.87
    w.export_to(str(tmp / "essai"), w.view, []); assert len(json.loads((tmp / "essai.cub").read_text())["resolutions"]) == 7
    w.export_to("/nulle/part.cub", w.view, []); yield 500
    shot("7_export")
    assert [texts(r)[0] for r in w.times] == ["#6 · 41,87", "#7 · 47,30", "#4 · 49,05", "#5 · 52,80", "#3 · 55,40", "#2 · 58,31", "#1 · 1:01,20"]
    assert [[t for t in texts(r) if t in ("1", "2", "3", "4", "Moins de coups", "Dernière partie")] for r in w.times][:4] == [
        ["1", "Moins de coups"], ["2", "Dernière partie"], ["3"], []]
    w.show_session("Hier"); assert len(w.visible_solves()) == 1
    yield from mix()
    assert space() and s.running and "en cours" in w.verdict.get_label()
    w.on_cancel(); assert not s.running and w.can_start
    space(); import time; s.started = time.monotonic() - 47.32
    yield 300
    shot("3_chrono"); unmix(time.monotonic()); assert not s.running and not w.can_start and w.mix.score == 0 and w.view == "Aujourd'hui"
    assert w.fireworks.get_visible() and "COUPS : 20 MOUV" in w.state_label.get_label()   # 47 s ne bat pas 41,87, mais 20 coups battent 55
    assert w.stats[1][1].get_label() == "20" and w.stats[1][2].get_label().endswith(" #8")
    assert w.stats[3][1].get_label() == c.fmt(sum(x["temps"] for x in w.visible_solves()) / 8) and w.stats[5][1].get_label() == "–"
    assert [x.get_label() for x in w.average_moves] == ["61,5 coups", "52,8 coups", "– coups"] and not w.champion.get_reveal_child()
    blinking = lambda: [texts(r)[0] for r in w.times if r.has_css_class("clignote")]
    assert blinking() == [texts(r)[0] for r in w.times if "Dernière partie" in texts(r)]; w.refresh_times(); assert len(blinking()) == 1
    yield 1900
    shot("6_coups"); w.blink_until = 0; w.refresh_times(); assert not blinking()
    assert not s.solves[-1]["manuel"] and len(w.visible_solves()) == 8
    s.delete(s.solves[-1])
    w.on_key(None, Gdk.KEY_m); assert not w.armed and not w.arm_button.get_sensitive()
    yield from mix()
    w.on_key(None, Gdk.KEY_m); assert w.armed and not s.running and "PREMIER MOUVEMENT" in w.state_label.get_label()
    yield 400
    shot("6_depart"); w.on_arm(); turn("U", 90); assert not s.running     # annulé : tourner ne lance rien
    turn("U'", 95); yield 1500
    w.on_arm(); ev("status", "scan", 0); ev("status", "ready", 0); ev("state", s.state, 0); assert not w.armed
    w.on_arm(); assert w.armed; unmix(100); assert not s.running and not w.armed and s.solves[-1]["mouvements"] == 20
    assert s.solves[-1]["temps"] == 0 and s.solves[-1]["melange"] >= 75; s.delete(s.solves[-1])
    yield from mix()
    space(); s.started = time.monotonic() - 38.5; unmix(time.monotonic())
    assert w.fireworks.get_visible() and "SUPER VAINQUEUR" in w.state_label.get_label() and w.champion.get_reveal_child()
    yield 1900
    shot("6_record")
    yield from mix()
    space(); assert s.running and not w.fireworks.get_visible() and not w.champion.get_reveal_child(); w.on_cancel(); unmix(0)
    s.delete(s.solves[-1]); s.last = None
    w.add_session("  Soir "); assert w.view == s.name == "Soir" and not w.visible_solves()
    yield from mix()
    space(); unmix(time.monotonic()); assert s.solves[-1]["session"] == "Soir"
    w.fireworks.start(); yield 5200
    assert not w.fireworks.get_visible() and w.fireworks.tick is None      # s'éteint tout seul
    s.delete(s.solves[-1]); w.ask_session()
    yield 400
    assert not w.on_key(None, SP); shot("4_session"); w.get_visible_dialog().force_close()
    yield 400
    w.remove_session("Soir"); assert w.view == "Aujourd'hui" and s.name is None
    w.add_session("Entraînement"); w.show_session("Aujourd'hui"); w.toggle_theme(); w.view_net.set_active(True); ev("battery", 19, 0)
    yield from mix()
    yield 700
    assert json.loads((tmp / "reglages.json").read_text()) == {"sombre": True, "sessions": ["Entraînement"]}
    yield 400
    shot("5_sombre")
    cloud, n = w.syncer.cloud, len(s.solves)
    assert not w.sync_label.get_visible()
    w.show_account(); d = w.account; yield 400
    def refuse(browse, cancelled):
        while not cancelled.is_set(): time.sleep(.01)
        raise CloudError("Connexion annulée")
    d.identify = refuse; d.sign_in(); yield 300
    assert d.stop.get_visible() and not d.actions.get_sensitive() and "navigateur" in d.message.get_label(); shot("8_compte")
    d.cancelled.set(); yield 300
    assert "annulée" in d.message.get_label() and cloud.email is None and d.actions.get_sensitive()
    d.identify = lambda browse, cancelled: ("joueur@example.com", ""); d.sign_in(); yield 500
    assert len(s.solves) == n + 1 and w.sync_label.get_label() == d.status.get_label() == "Scores synchronisés"
    assert "Tablette" in w.settings.sessions and "Entraînement" in w.settings.sessions; shot("8_connecte")
    assert "Joueur Essai" in texts(w.account_button) and texts(d.identity)[-2:] == ["Joueur Essai", "joueur@example.com"]
    cloud.mode = "panne"; w.penalize("+2"); yield 300
    assert "Hors ligne" in w.sync_label.get_label()
    cloud.mode = None; w.syncer.request(); yield 300
    assert any(x.get("penalite") == "+2" for x in cloud.data["resolutions"])
    s.delete(s.solves[0]); s.delete(s.solves[0]); yield 400             # la seconde pendant l'envoi de la première
    assert len(cloud.data["resolutions"]) == n - 1 and len(cloud.data["supprimes"]) >= 2
    d.sign_out(); yield 300
    assert w.account_button.get_label() == "Compte"
    assert cloud.email is None and not w.sync_label.get_visible() and len(s.solves) == n - 1; d.force_close()

def activate(a):
    it = steps(a)
    def step():
        global code
        try: GLib.timeout_add(next(it), step)
        except StopIteration: code = 0; print("INTERFACE OK"); a.quit()
        except Exception: traceback.print_exc(); a.quit()
        return False
    step()

app = Adw.Application(application_id="local.ChronoCubeTest"); app.connect("activate", activate); app.run()
sys.exit(code)
