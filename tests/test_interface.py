"""Pilote la vraie fenêtre avec un cube simulé. Avec un dossier en argument, y enregistre des captures."""
import json, sys, tempfile, traceback
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
import cubissimo as c, cube
from scramble import Scramble
from session import Session
from gi.repository import Adw, Gdk, GLib, Gtk

out = sys.argv[1] if len(sys.argv) > 1 else None
tmp = Path(tempfile.mkdtemp())
now, hier = datetime.now(), datetime.now() - timedelta(days=1)
def solve(t, m, d=now, **k): return dict(date=d.isoformat(timespec="seconds"), temps=t, mouvements=m, approximatif=False, manuel=False, coupure=False, **k)
(tmp / "temps.json").write_text(json.dumps([solve(70.5, 80, hier)] + [solve(t, m) for t, m in
    ((61.2, 88), (58.31, 71), (55.4, 69), (49.05, 62), (52.8, 66), (41.87, 55), (47.3, 61))]))
SP, resets, code = Gdk.KEY_space, [], 1

def steps(a):
    s = Session(tmp); w = c.Window(a, s, lambda: resets.append(1)); w.present(); ev = w.on_event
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
    w.scramble = Scramble("U R2 F L' D B2 U' R F' L D2 B' U R' F2 D' L B R2 U'".split())
    for m in "U R R F L' D".split(): ev("move", m, 0)
    assert w.scramble.done == 5 and not w.scramble.off
    yield 400
    shot("2_melange")
    n = len(s.solves); assert space() and s.running
    ev("move", "D'", 0); ev("status", "scan", 0)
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
    w.show_session("Hier"); assert len(w.visible_solves()) == 1
    ev("move", "U", 0); assert space() and s.running
    w.on_cancel(); assert not s.running
    space(); import time; s.started = time.monotonic() - 47.32
    yield 300
    shot("3_chrono"); ev("move", "U'", time.monotonic()); assert not s.running and w.view == "Aujourd'hui"
    assert not w.fireworks.get_visible()                      # 47 s ne bat pas 41,87
    assert not s.solves[-1]["manuel"] and len(w.visible_solves()) == 8
    s.delete(s.solves[-1])
    ev("move", "R", 0); space(); s.started = time.monotonic() - 38.5; ev("move", "R'", time.monotonic())
    assert w.fireworks.get_visible() and "BRAVO" in w.state_label.get_label()
    yield 1900
    shot("6_record")
    ev("move", "R", 0); space(); assert s.running and not w.fireworks.get_visible(); w.on_cancel(); ev("move", "R'", 0)
    s.delete(s.solves[-1]); s.last = None
    w.add_session("  Soir "); assert w.view == s.name == "Soir" and not w.visible_solves()
    ev("move", "F", 0); space(); ev("move", "F'", time.monotonic()); assert s.solves[-1]["session"] == "Soir"
    w.fireworks.start(); yield 5200
    assert not w.fireworks.get_visible() and w.fireworks.tick is None      # s'éteint tout seul
    s.delete(s.solves[-1]); w.ask_session()
    yield 400
    assert not w.on_key(None, SP); shot("4_session"); w.get_visible_dialog().force_close()
    yield 400
    w.remove_session("Soir"); assert w.view == "Aujourd'hui" and s.name is None
    w.add_session("Entraînement"); w.show_session("Aujourd'hui"); w.toggle_theme(); w.view_net.set_active(True); ev("battery", 19, 0)
    for m in "U R R".split(): ev("move", m, 0)
    assert json.loads((tmp / "reglages.json").read_text()) == {"sombre": True, "sessions": ["Entraînement"]}
    yield 400
    shot("5_sombre")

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
