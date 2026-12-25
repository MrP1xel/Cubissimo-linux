#!/usr/bin/env python3
"""Cubissimo : chronomètre pour Rubik's Connected / GoCube."""
import json
import logging
import math
import signal
import sys
import time
from datetime import date, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

import cube  # noqa: E402
from account import AccountDialog, Syncer, avatar  # noqa: E402
from cloud import Cloud  # noqa: E402
from fireworks import BURSTS, Fireworks  # noqa: E402
from gauge import Gauge, Ring, rgb  # noqa: E402
from mix import ORANGE, UNLOCK, Estimator, Mix  # noqa: E402
from scramble import Scramble  # noqa: E402
from session import DATA, Session, average, average_moves, best, countable, export, fewest, fmt, medals, overall, points_text, ranked, value  # noqa: E402

VERSION = "1.4.0"
ICONS = Path(__file__).parent / "icons"
APP_ID = "io.github.MrP1xel.Cubissimo"
log = logging.getLogger("cube.ui")
COLORS = {"U": (1.0, 1.0, 1.0), "D": (1.0, 0.84, 0.0), "F": (0.16, 0.78, 0.25),
          "B": (0.15, 0.39, 0.92), "R": (0.89, 0.20, 0.20), "L": (1.0, 0.48, 0.0)}
UNKNOWN = (0.62, 0.63, 0.66)
LIGHT = dict(bg="#f6f5f4", bar="#ebebeb", side="#efefef", card="#ffffff", line="#d8d8d8", text="#1c1c1e",
             dim="#5f6673", accent="#2f7fe0", accent_h="#2670cc", select="#dbe9ff", hover="#e4e4e6",
             good="#147a34", good_bg="#e6f5ea", on_good="#ffffff", bad="#b3261e",
             warn="#a85400", warn_bar="#e67e00", bad_bar="#d93025", good_bar="#1e9e4a")
DARK = dict(bg="#1b1c20", bar="#25262b", side="#212226", card="#292a30", line="#3d3f47", text="#f3f3f5",
            dim="#a9afbb", accent="#2f7fe0", accent_h="#4a92ea", select="#24406a", hover="#34363d",
            good="#63d488", good_bg="#1d3a28", on_good="#10231a", bad="#ff8a80",
            warn="#ffb454", warn_bar="#f59a23", bad_bar="#f0635a", good_bar="#3fbf6b")
CSS = """
window.cc { background: $bg; color: $text; }
.cc headerbar { background: $bar; color: $text; border-bottom: 1px solid $line; box-shadow: none; min-height: 54px; }
.cc .marque { font-size: 17px; font-weight: 700; }
.cc .cote { background: $side; border-right: 1px solid $line; padding: 16px 10px; }
.cc .titre { font-size: 12px; font-weight: 700; color: $dim; letter-spacing: 0.3px; }
.cc .discret { color: $dim; font-size: 13px; }
.cc list { background: transparent; }
.cc .cote row { border-radius: 8px; padding: 9px 10px; margin: 1px 0; color: $text; background: transparent; }
.cc .cote row:hover { background: $hover; }
.cc .cote row:selected { background: $select; font-weight: 700; }
.cc .carte { background: $card; border: 1px solid $line; border-radius: 12px; }
.cc .direct { transition: border-color 600ms ease-out, box-shadow 600ms ease-out; }
.cc .direct.pret { border-color: $good_bar; box-shadow: 0 0 0 3px $good_bar; }
.cc .coche { background: $good_bar; color: #ffffff; border-radius: 99px; min-width: 40px; min-height: 40px; }
.cc .verdict { font-size: 13px; }
.cc .score { font-size: 25px; font-weight: 800; font-feature-settings: "tnum"; }
.cc .rouge { color: $bad; }
.cc .orange { color: $warn; }
.cc .vert { color: $good; }
.cc button.b { transition: background 300ms, opacity 300ms; background: $card; color: $text; border: 1px solid $line; border-radius: 9px; font-weight: 700;
  padding: 8px 16px; box-shadow: none; }
.cc button.b:hover { background: $hover; }
.cc button.b.principal, .cc button.b:checked { background: $accent; border-color: $accent; color: #ffffff; }
.cc button.b.principal:hover { background: $accent_h; }
.cc button.b.grand { padding: 12px 26px; font-size: 16px; }
.cc button.b:disabled { opacity: 0.45; }
.cc button.nu { background: transparent; box-shadow: none; border: none; color: $dim; padding: 4px; min-width: 24px; min-height: 24px; }
.cc button.nu:hover { background: $hover; color: $text; }
.cc button:focus-visible, .cc row:focus-visible { outline: 2px solid $accent; outline-offset: 2px; }
.cc .melange { font-size: 19px; padding: 14px 16px; }
.cc .chrono { font-size: 124px; font-weight: 800; font-feature-settings: "tnum"; color: $text; }
.cc .chrono.long { font-size: 96px; }
.cc .chrono.marche { color: $accent; }
.cc .etat { font-size: 15px; font-weight: 700; color: $dim; }
.cc .etat.pret { color: $good; }
.cc .stat { padding: 9px 6px; }
.cc .stat .n { font-size: 25px; font-weight: 800; font-feature-settings: "tnum"; }
.cc .stat.record { background: $good_bg; border: 2px solid $good; }
.cc .stat.record .n { color: $good; }
.cc .temps row { padding: 0; background: transparent; border-bottom: 1px solid $line; color: $text; }
.cc .temps row .ligne { padding: 5px 2px 5px 8px; border-left: 4px solid transparent; font-feature-settings: "tnum"; font-size: 15px; }
.cc .temps row.record .ligne { background: $good_bg; border-left-color: $good; color: $good; font-weight: 700; }
.cc .super { background: #1b1c20; color: #ffd54a; border: 3px solid #ffd54a; border-radius: 18px; font-size: 44px;
  font-weight: 800; padding: 18px 34px; }
.cc .note { font-size: 12px; font-weight: 400; color: $dim; }
.cc .note.record { color: $good; font-weight: 700; }
.cc .medaille { color: #1c1c1e; border-radius: 99px; min-width: 20px; min-height: 20px; font-size: 12px; font-weight: 800; }
.cc .medaille.or { background: #ffca28; box-shadow: inset 0 0 0 2px #c79100; }
.cc .medaille.argent { background: #cfd8dc; box-shadow: inset 0 0 0 2px #8a979e; }
.cc .medaille.bronze { background: #d99058; box-shadow: inset 0 0 0 2px #97572a; }
.cc .points { font-size: 11px; font-weight: 400; color: $dim; }
.cc .erreur { color: $bad; }
.cc .nom { font-size: 17px; font-weight: 700; }
@keyframes clignote { to { background-color: rgba(255, 193, 7, 0.55); } }
.cc .temps row.clignote { animation: clignote 400ms ease-in-out infinite alternate; }
.cc floating-sheet > sheet { background: $card; color: $text; }
.cc floating-sheet entry { background: $bg; color: $text; }
.cc .point { font-size: 13px; color: $dim; }
.cc .point.ok { color: $good; }
.cc .alerte { color: $bad; font-weight: 700; font-size: 13px; }
"""
STATUS = {"scan": "Recherche du cube…", "connect": "Connexion…", "ready": "Cube connecté",
          "error": "Bluetooth indisponible"}
FIXED = ("Aujourd'hui", "Hier", "Tous les temps")
FEWEST = "MOINS DE COUPS"
MEDALS = (("or", "Médaille d'or"), ("argent", "Médaille d'argent"), ("bronze", "Médaille de bronze"))
BLINK = 8            # secondes pendant lesquelles la partie finie clignote dans la liste
ROWS = 200           # lignes affichées au plus dans la liste des temps


def _rounded(cr, x, y, w, r):
    cr.new_sub_path()
    for i, (cx, cy) in enumerate(((x + w - r, y + r), (x + w - r, y + w - r),
                                  (x + r, y + w - r), (x + r, y + r))):
        cr.arc(cx, cy, r, (i - 1) * math.pi / 2, i * math.pi / 2)
    cr.close_path()


def draw_net(cr, width, height, state):
    """Patron déplié : les six faces."""
    s = min(width / 12.9, height / 9.6)
    ox, oy = (width - 12.6 * s) / 2, (height - 9.4 * s) / 2
    for f, (fx, fy) in {"U": (1, 0), "L": (0, 1), "F": (1, 1), "R": (2, 1),
                        "B": (3, 1), "D": (1, 2)}.items():
        base = cube.FACES.index(f) * 9
        for i in range(9):
            cr.set_source_rgb(*(COLORS[state[base + i]] if state else UNKNOWN))
            _rounded(cr, ox + (fx * 3.2 + i % 3) * s + s * .05,
                     oy + (fy * 3.2 + i // 3) * s + s * .05, s * .9, s * .16)
            cr.fill_preserve()
            cr.set_source_rgba(0, 0, 0, .35)
            cr.set_line_width(1)
            cr.stroke()


def draw_3d(cr, width, height, state):
    """Vue isométrique : haut, droite, avant."""
    scale = min(width / 5.6, height / 6.4)
    c30, s30 = math.cos(math.pi / 6), 0.5

    def project(p):
        x, y, z = p
        return width / 2 + (x - z) * c30 * scale, height / 2 + ((x + z) * s30 - y) * scale

    for i, (pos, n) in enumerate(cube.STICKERS):
        if sum(n) < 0:
            continue
        axes = [a for a in range(3) if n[a] == 0]

        def corner(da, db, h):
            p = [pos[k] + n[k] * .5 for k in range(3)]
            p[axes[0]] += da * h
            p[axes[1]] += db * h
            return project(p)
        for h, color in ((.5, (.07, .07, .08)), (.43, COLORS[state[i]] if state else UNKNOWN)):
            for k, (da, db) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
                (cr.line_to if k else cr.move_to)(*corner(da, db, h))
            cr.close_path()
            cr.set_source_rgb(*color)
            cr.fill()


def label(text="", *classes, **props):
    return Gtk.Label(label=text, css_classes=list(classes), **props)


def button(text, action, *classes, **props):
    b = Gtk.Button(label=text, css_classes=["b", *classes], **props)
    b.connect("clicked", lambda *_: action())
    return b


def box(*children, vertical=True, **props):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, **props)
    for c in children:
        b.append(c)
    return b


def margins(n):
    return dict(margin_top=n, margin_bottom=n, margin_start=n, margin_end=n)


class Settings:
    """Thème et noms des sessions personnelles."""

    def __init__(self, folder):
        self.file = folder / "reglages.json"
        data = json.loads(self.file.read_text()) if self.file.exists() else {}
        self.dark, self.sessions = data.get("sombre", False), data.get("sessions", [])

    def save(self):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps({"sombre": self.dark, "sessions": self.sessions}, ensure_ascii=False))


class Window(Adw.ApplicationWindow):
    def __init__(self, app, session, reset_solved, cloud=None):
        super().__init__(application=app, title="Cubissimo", default_width=1200, default_height=780,
                         css_classes=["cc"])
        self.session, self.reset_solved = session, reset_solved
        self.settings = Settings(session.file.parent)
        self.status, self.battery = "scan", None
        self.waiting_reset = False   # réinitialisation demandée, en attente de confirmation
        self.armed = False          # le chrono partira au premier mouvement
        self.fresh, self.blink_until = None, 0.0     # partie qui vient de finir : sa ligne clignote
        self.need_reset = False      # à demander dès que le cube sera reconnecté
        self.held = False            # barre espace maintenue : sa répétition ne compte pas
        self.view = FIXED[0]
        self.scramble = Scramble()
        self.mix = Mix()
        self.estimator = Estimator(lambda *result: GLib.idle_add(self.on_distance, *result))
        self.estimator.start()
        self.syncer = Syncer(cloud or Cloud(session.file.parent), session, self.on_merged, self.on_sync_status)
        self.account = None          # fenêtre du compte, si elle est ouverte
        self.css = Gtk.CssProvider()
        # Au-dessus d'un éventuel thème GTK personnalisé, sinon ses couleurs se mélangent aux nôtres.
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.css, 900)

        self.record = None           # dernier temps s'il a battu un record
        self.praise = ""             # et la phrase qui le dit
        self.fireworks = Fireworks([COLORS[f] for f in "DFBRL"])    # sans le blanc, invisible en clair
        overlay = Gtk.Overlay(child=box(self._header(), self._body()))
        overlay.add_overlay(self.fireworks)
        self.champion = Gtk.Revealer(child=label("★ SUPER VAINQUEUR ★", "super"), can_target=False,
                                     transition_type=Gtk.RevealerTransitionType.CROSSFADE, transition_duration=400,
                                     halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        overlay.add_overlay(self.champion)
        self.fireworks.connect("hide", lambda *_: self.champion.set_reveal_child(False))
        self.toasts = Adw.ToastOverlay(child=overlay)
        self.set_content(self.toasts)
        self.apply_theme()
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        keys.connect("key-released", self.on_key_released)
        self.add_controller(keys)
        self.refresh_sessions()
        self.refresh_times()
        self.refresh()
        self.add_tick_callback(self.on_tick)
        self.set_focus(None)
        session.on_change = self.syncer.request
        self.connect("notify::is-active", lambda *_: self.is_active() and self.syncer.refresh())
        GLib.timeout_add_seconds(300, lambda: (self.syncer.request(), True)[1])     # après une panne de réseau
        self.syncer.request()

    # --- Construction ---

    def _header(self):
        header = Adw.HeaderBar(title_widget=Gtk.Box())
        self.logo = Gtk.Image(pixel_size=32, margin_start=6)
        header.pack_start(self.logo)
        header.pack_start(label("Cubissimo", "marque", margin_start=2))
        header.pack_end(button("+ Session", self.ask_session, "principal", valign=Gtk.Align.CENTER))
        self.theme_button = button("Sombre", self.toggle_theme, valign=Gtk.Align.CENTER)
        header.pack_end(self.theme_button)
        self.export_button = button("Exporter", self.ask_export, valign=Gtk.Align.CENTER, tooltip_text=
                                    "Enregistre les temps de la liste affichée dans un fichier .cub (JSON)")
        header.pack_end(self.export_button)
        self.account_button = button("", self.show_account, valign=Gtk.Align.CENTER, visible=self.syncer.cloud.available)
        self.show_identity()
        header.pack_end(self.account_button)
        return header

    def _body(self):
        return box(self._sidebar(), self._center(), self._right(), vertical=False, vexpand=True)

    def _sidebar(self):
        self.sessions = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        self.sessions.connect("row-selected", self.on_session)
        self.link_label = label("", "point", xalign=0, wrap=True)
        self.battery_label = label("", "point", xalign=0)
        self.sync_label = label("", "point", xalign=0, wrap=True, visible=False)
        return box(label("SESSIONS", "titre", xalign=0, margin_start=10),
                   Gtk.ScrolledWindow(child=self.sessions, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER),
                   box(self.link_label, self.battery_label, self.sync_label, spacing=4, margin_start=10),
                   spacing=8, width_request=190, css_classes=["cote"])

    def _center(self):
        self.scramble_label = label("", "melange", "carte", wrap=True, justify=Gtk.Justification.CENTER)
        self.chrono = label("", "chrono")
        self.state_label = label("", "etat", wrap=True, justify=Gtk.Justification.CENTER)
        self.main_button = button("Démarrer", self.on_main, "principal", "grand")
        self.plus_button = button("+2", lambda: self.penalize("+2"), "grand", tooltip_text=
                                  "Ajoute 2 secondes au dernier temps.\nEn compétition : cube presque résolu, "
                                  "une face mal alignée.\nRéappuie pour annuler (touche 2).")
        self.dnf_button = button("DNF", lambda: self.penalize("DNF"), "grand", tooltip_text=
                                 "« Did Not Finish » : résolution non terminée.\nLe dernier temps ne peut plus être "
                                 "ton meilleur.\nRéappuie pour annuler (touche D).")
        self.scramble_button = button("Nouveau mélange", self.new_scramble, "grand")
        self.cancel_button = button("Annuler", self.on_cancel, "grand")
        self.arm_button = button("", self.on_arm, tooltip_text=
                                 "À cliquer quand le cube est mélangé : le chrono partira tout seul\n"
                                 "dès que tu tourneras une face (touche M)")
        self.solved_button = button("Mon cube est résolu", self.on_solved, tooltip_text=
                                    "À cliquer cube résolu en main, si l'écran ne correspond plus au cube")
        buttons = box(self.main_button, self.plus_button, self.dnf_button, self.scramble_button, self.cancel_button,
                      vertical=False, spacing=10, halign=Gtk.Align.CENTER)
        self.stats, self.average_moves = [], []
        cards = Gtk.Grid(column_spacing=12, row_spacing=12, column_homogeneous=True)
        for i, name in enumerate(("MEILLEUR TEMPS", FEWEST, "RÉSOLUTIONS",
                                  "MOYENNE TOTALE", "MOYENNE DE 5", "MOYENNE DE 15")):
            number, title = label("", "n"), label(name, "titre", ellipsize=Pango.EllipsizeMode.END)
            card = box(number, title, spacing=2, css_classes=["carte", "stat"])
            if i >= 3:
                self.average_moves.append(label("", "discret"))
                card.append(self.average_moves[-1])
            cards.attach(card, i % 3, i // 3, 1, 1)
            self.stats.append((card, number, title))
        self.alert = label("", "alerte", wrap=True, justify=Gtk.Justification.CENTER)
        middle = box(self.chrono, self.state_label, box(margin_top=6), buttons,
                     box(self.arm_button, self.solved_button, vertical=False, spacing=10, halign=Gtk.Align.CENTER),
                     spacing=12, valign=Gtk.Align.CENTER, vexpand=True)
        return box(self.scramble_label, middle, cards, self.alert,
                   label("Espace : démarrer ou arrêter  ·  M : cube mélangé  ·  2 : +2  ·  D : DNF", "discret"),
                   spacing=16, hexpand=True, **margins(24))

    def _right(self):
        self.area = Gtk.DrawingArea(content_height=230, hexpand=True, accessible_role=Gtk.AccessibleRole.IMG)
        self.area.update_property([Gtk.AccessibleProperty.LABEL], ["État actuel du cube, blanc en haut, vert devant, rouge à droite"])
        self.area.set_draw_func(self.draw)
        self.view_3d = Gtk.ToggleButton(label="Vue 3D", active=True, css_classes=["b"])
        self.view_net = Gtk.ToggleButton(label="Patron", group=self.view_3d, css_classes=["b"])
        self.view_3d.connect("toggled", lambda *_: self.area.queue_draw())
        self.verdict = label("", "verdict", xalign=0)
        self.percent = label("", "score", valign=Gtk.Align.END)
        self.gauge = Gauge(UNLOCK)
        meter = box(box(box(label("MÉLANGE", "titre", xalign=0), self.verdict, hexpand=True), self.percent, vertical=False),
                    self.gauge, spacing=4)
        self.ring = Ring(self.area)
        self.check = Gtk.Revealer(child=Gtk.Image(icon_name="object-select-symbolic", pixel_size=24, css_classes=["coche"]),
                                  transition_type=Gtk.RevealerTransitionType.CROSSFADE, transition_duration=600,
                                  halign=Gtk.Align.END, valign=Gtk.Align.START, can_target=False, **margins(16))
        self.cube_card = Gtk.Overlay(css_classes=["carte", "direct"], child=box(
            label("CUBE EN DIRECT", "titre", xalign=0),
            box(self.view_3d, self.view_net, vertical=False, spacing=8, halign=Gtk.Align.CENTER),
            self.area, meter, spacing=8, **margins(16)))
        self.cube_card.add_overlay(self.ring)
        self.cube_card.add_overlay(self.check)
        self.times = Gtk.ListBox(css_classes=["temps"], selection_mode=Gtk.SelectionMode.NONE)
        self.times.set_placeholder(label("Aucun temps dans cette session", "discret", margin_top=24))
        self.times_scroll = Gtk.ScrolledWindow(child=self.times, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.times_title = label("", "titre", xalign=0)
        head = self._columns(label("TEMPS", "titre", xalign=0), "MOUV.", "MOUV./S", Gtk.Box(width_request=28), "titre")
        times_card = box(self.times_title, head,
                         self.times_scroll,
                         spacing=6, **margins(16))
        return box(self.cube_card, box(times_card, css_classes=["carte"], vexpand=True),
                   spacing=16, width_request=420, hexpand=False, margin_top=24, margin_bottom=24, margin_end=24)

    @staticmethod
    def _columns(first, moves, speed, last, *classes):
        first.set_hexpand(True)
        return box(first, label(moves, *classes, xalign=1, width_request=52),
                   label(speed, *classes, xalign=1, width_request=68), last, vertical=False, spacing=6)

    def draw(self, _area, cr, width, height):
        if self.view_3d.get_active():
            draw_3d(cr, width, height, self.session.state)
        else:
            draw_net(cr, width, height, self.session.state)

    # --- Thème et sessions ---

    def apply_theme(self):
        dark = self.settings.dark
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.FORCE_DARK if dark else Adw.ColorScheme.FORCE_LIGHT)
        css = CSS
        for name, color in sorted(self.colors.items(), key=lambda kv: -len(kv[0])):
            css = css.replace("$" + name, color)
        self.css.load_from_string(css)
        self.theme_button.set_label("Clair" if dark else "Sombre")
        self.logo.set_from_file(str(ICONS / f"cubissimo-{'sombre' if dark else 'clair'}.svg"))

    @property
    def colors(self):
        return DARK if self.settings.dark else LIGHT

    def toggle_theme(self):
        self.settings.dark = not self.settings.dark
        self.settings.save()
        self.apply_theme()
        self.refresh()

    def refresh_sessions(self):
        self.sessions.remove_all()
        for name in (*FIXED, *self.settings.sessions):
            line = box(label(name, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END), vertical=False)
            if name not in FIXED:
                remove = Gtk.Button(icon_name="window-close-symbolic", css_classes=["nu"],
                                    tooltip_text="Retirer cette session (ses temps restent dans « Tous les temps »)")
                remove.connect("clicked", lambda _, n=name: self.remove_session(n))
                line.append(remove)
            row = Gtk.ListBoxRow(child=line)
            row.name_ = name
            self.sessions.append(row)
            if name == self.view:
                self.sessions.select_row(row)

    def on_session(self, _list, row):
        if row is None or row.name_ == self.view:
            return
        self.view = row.name_
        self.session.name = None if self.view in FIXED else self.view
        self.refresh_times()
        self.refresh()

    def ask_session(self):
        entry = Gtk.Entry(placeholder_text="Entraînement du soir", activates_default=True)
        dialog = Adw.AlertDialog(heading="Nouvelle session", body="Les prochains temps y seront rangés.",
                                 extra_child=entry, default_response="ok", close_response="non")
        dialog.add_response("non", "Annuler")
        dialog.add_response("ok", "Créer")
        dialog.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dialog.connect("response", lambda _, r: r == "ok" and self.add_session(entry.get_text()))
        dialog.present(self)
        entry.grab_focus()

    def ask_export(self):
        name = self.view.lower().replace("'", "-").replace("/", "-").replace(" ", "-")
        kind = Gtk.FileFilter(name="Temps Cubissimo (*.cub)", patterns=["*.cub"])
        dialog = Gtk.FileDialog(title="Exporter les temps", default_filter=kind,
                                initial_name=f"cubissimo-{name}-{date.today().isoformat()}.cub")
        view, solves = self.view, list(self.visible_solves())

        def chosen(dialog, result):
            try:
                file = dialog.save_finish(result)
            except GLib.Error:
                return                    # fenêtre fermée sans choisir
            self.export_to(file.get_path(), view, solves)
        dialog.save(self, None, chosen)

    def export_to(self, path, view, solves):
        path = Path(path)
        if path.suffix.lower() != ".cub":
            path = path.with_name(path.name + ".cub")
            if path.exists():             # la fenêtre d'enregistrement n'a pas pu demander pour ce nom-là
                self.toasts.add_toast(Adw.Toast(title=f"{path.name} existe déjà, choisis un autre nom", use_markup=False))
                return
        try:
            export(solves, view, path)
            text = f"{len(solves)} temps exportés dans {path.name}"
        except OSError as e:
            log.warning("export : %s", e)
            text = f"Export impossible : {e.strerror}"
        self.toasts.add_toast(Adw.Toast(title=text, use_markup=False))

    def add_session(self, name):
        name = name.strip()[:40]
        if not name:
            return
        if name not in FIXED and name not in self.settings.sessions:
            self.settings.sessions.append(name)
            self.settings.save()
        self.show_session(name)

    def remove_session(self, name):
        self.settings.sessions.remove(name)
        self.settings.save()
        self.show_session(FIXED[0] if self.view == name else self.view)

    def show_session(self, name):
        self.view = name
        self.session.name = None if name in FIXED else name
        self.refresh_sessions()
        self.refresh_times()
        self.refresh()

    def visible_solves(self):
        solves = self.session.solves
        if self.view == "Tous les temps":
            return solves
        if self.view in FIXED:
            day = date.today() - timedelta(days=FIXED.index(self.view))
            return [s for s in solves if s["date"].startswith(day.isoformat())]
        return [s for s in solves if s.get("session") == self.view]

    # --- Compte en ligne ---

    def show_account(self):
        self.account = AccountDialog(self.syncer, button, label, box)
        self.account.present(self)

    def show_identity(self):
        """Le bouton du compte porte la photo et le nom du joueur connecté."""
        cloud = self.syncer.cloud
        if cloud.email:
            name = label(cloud.name, ellipsize=Pango.EllipsizeMode.END, max_width_chars=16)
            self.account_button.set_child(box(avatar(cloud, 24), name, vertical=False, spacing=8))
            self.account_button.set_tooltip_text(f"Compte en ligne : {cloud.email}")
        else:
            self.account_button.set_label("Compte")
            self.account_button.set_tooltip_text("Retrouve tes temps sur tous tes appareils")

    def on_sync_status(self):
        self.show_identity()
        self.sync_label.set_label(self.syncer.status)
        self.sync_label.set_visible(bool(self.syncer.status))
        if self.account:
            self.account.on_status()

    def on_merged(self, sessions):
        """Des temps d'un autre appareil sont arrivés, peut-être dans des sessions inconnues ici."""
        new = [name for name in sorted(sessions) if name not in self.settings.sessions and name not in FIXED]
        if new:
            self.settings.sessions += new
            self.settings.save()
            self.refresh_sessions()
        self.refresh_times()

    # --- Actions ---

    def on_key(self, _controller, key, *_):
        if self.get_visible_dialog():
            return False
        if key == Gdk.KEY_space:
            # Réservé au chrono : jamais au bouton qui a le focus (Entrée l'active toujours).
            if not self.held:
                self.held = True
                self.on_main()
            return True
        elif key in (Gdk.KEY_2, Gdk.KEY_KP_2, Gdk.KEY_eacute) and self.plus_button.get_sensitive():
            self.penalize("+2")
            return True
        elif key in (Gdk.KEY_d, Gdk.KEY_D) and self.dnf_button.get_sensitive():
            self.penalize("DNF")
            return True
        elif key in (Gdk.KEY_m, Gdk.KEY_M) and self.arm_button.get_sensitive() and not self.session.running:
            self.on_arm()
            return True
        return False

    def on_key_released(self, _controller, key, *_):
        if key == Gdk.KEY_space:
            self.held = False

    def on_main(self):
        if self.session.running:
            self.on_solved()
        elif self.start():
            self.refresh()

    def start(self, now=None):
        self.armed = False
        if not self.can_start or not self.session.go(now, self.mix.score):
            return False
        log.info("GO")
        self.fireworks.stop()
        return True

    def on_arm(self):
        """« Cube mélangé » : le chrono partira au premier mouvement. Un second appui annule."""
        self.armed = not self.armed and self.can_start
        self.refresh()

    @property
    def can_start(self):
        """Le chrono reste bloqué tant que le cube n'est pas assez mélangé."""
        return self.session.can_go and self.mix.unlocked

    def follow_mix(self, move=None):
        """Met à jour le score. Pendant le chrono, il garde sa valeur de départ."""
        s = self.session
        if not s.calibrated or s.state is None:
            self.mix.reset()
        elif not s.running and self.mix.follow(s.state, move):
            self.estimator.ask(self.mix.state, self.mix.limit)

    def on_distance(self, state, distance):
        if not self.session.running and self.mix.rate(state, distance) and self.can_start:
            self.ring.play(rgb(self.colors["good_bar"]))
        self.refresh()
        return GLib.SOURCE_REMOVE

    def on_cancel(self):
        self.session.cancel()
        self.follow_mix()
        self.refresh()

    def on_solved(self):
        """Le joueur affirme que le cube est résolu : fin manuelle si le chrono tourne."""
        s = self.session
        self.armed = False
        if s.running:
            log.info("fin manuelle")
            s.finish()
            self.after_solve()
        else:
            s.elapsed, s.last = 0.0, None
        self.ask_reset()
        self.follow_mix()
        self.refresh()

    def ask_reset(self):
        self.need_reset = not self.session.connected
        self.waiting_reset = self.session.connected
        if self.session.connected:
            self.reset_solved()

    def after_solve(self):
        self.scramble = Scramble()
        self.fresh, self.blink_until = self.session.last, time.monotonic() + BLINK
        if self.view in ("Hier", "Tous les temps"):
            self.show_session(FIXED[0])     # sinon le nouveau temps n'apparaîtrait pas dans la bonne liste
        else:
            self.refresh_times()
        last = self.session.last
        # Il faut un temps à battre : le tout premier d'une liste n'est pas un exploit.
        lists = self.visible_solves(), self.session.solves
        faster = any(len(solves) > 1 and best(solves) is last for solves in lists)
        shorter = any(len(countable(solves)) > 1 and fewest(solves) is last for solves in lists)
        if faster or shorter:
            self.record = last
            self.praise = ("SUPER VAINQUEUR — RECORD DE TEMPS ET DE COUPS !" if faster and shorter
                           else "BRAVO — NOUVEAU MEILLEUR TEMPS !" if faster
                           else f"BRAVO — RECORD DU MOINS DE COUPS : {last['mouvements']} MOUVEMENTS !")
            self.fireworks.start(BURSTS * 2 if faster and shorter else BURSTS)
            # Sans animations, le feu d'artifice ne se montre pas : la phrase d'état suffit.
            self.champion.set_reveal_child(faster and shorter and self.fireworks.get_visible())

    def new_scramble(self):
        self.scramble = Scramble()
        self.refresh()

    def penalize(self, penalty):
        solves = self.visible_solves()
        if solves and not self.session.running:
            self.session.penalize(solves[-1], penalty)
            self.refresh_times()
            self.refresh()

    def on_event(self, name, value_, now):
        """Événement de la liaison Bluetooth (déjà dans le fil de l'interface)."""
        s, count, before = self.session, len(self.session.solves), self.session.state
        if name == "status":
            self.status = value_
            s.set_connected(value_ == "ready")
            if value_ != "ready":
                self.armed = False          # le premier mouvement pourrait passer inaperçu
                self.need_reset |= self.waiting_reset
                self.waiting_reset = False
            elif self.need_reset:
                self.ask_reset()
        elif name == "battery":
            self.battery = value_
        elif name == "move":
            if self.armed:
                self.start(now)
            s.on_move(value_, now)
        elif name == "state":
            s.on_state(value_, now)
            if self.waiting_reset and cube.is_solved(value_):
                self.waiting_reset = False
                s.calibrate()
        if len(s.solves) != count:
            self.after_solve()
        self.follow_mix(value_ if name == "move" else None)
        if name != "state" or s.state != before or s.calibrated:
            self.refresh()
        return GLib.SOURCE_REMOVE

    def on_tick(self, *_):
        if self.session.running:
            self.show_time(time.monotonic() - self.session.started)
        return GLib.SOURCE_CONTINUE

    # --- Affichage ---

    def show_time(self, seconds):
        self.chrono.set_label(fmt(seconds))
        wanted = ["chrono"] + (["marche"] if self.session.running else []) + (["long"] if seconds >= 60 else [])
        if self.chrono.get_css_classes() != wanted:
            self.chrono.set_css_classes(wanted)

    def status_text(self):
        """Phrase d'état et si elle doit ressortir en vert."""
        s = self.session
        if s.running:
            text = f"C'EST PARTI — {s.moves} MOUVEMENTS"
            return (text + "\nAprès une coupure, appuie sur Espace si le chrono ne s'arrête pas" if s.dropped else text), False
        if self.need_reset:
            return "Garde le cube résolu, j'attends la reconnexion", False
        if not s.connected:
            return {"scan": "Tourne une face pour réveiller le cube", "connect": "Connexion au cube…",
                    "error": "Active le Bluetooth de l'ordinateur"}.get(self.status, ""), False
        if self.waiting_reset:
            return "Lecture de l'état du cube…", False
        if not s.calibrated:
            return "Résous le cube, puis clique sur « Mon cube est résolu »", False
        if s.can_go and not self.mix.unlocked:
            return "Continue à mélanger pour débloquer le chrono", False
        if self.armed:
            return "PRÊT — DÉPART AU PREMIER MOUVEMENT", True
        if s.can_go:
            if s.tracker.gaps:
                return "PRÊT — BARRE ESPACE POUR DÉMARRER\nLe cube s'est éteint, l'affichage peut être décalé", True
            return "PRÊT — BARRE ESPACE POUR DÉMARRER", True
        if s.last and s.last is self.record:
            return self.praise, True
        if s.last:
            place = next((i for i, x in enumerate(ranked(self.visible_solves()), 1) if x is s.last), None)
            end = "temps enregistré" if place is None else f"{place}{'er' if place == 1 else 'e'} temps sur {len(self.visible_solves())}"
            return f"RÉSOLU — {end}" + (", fin vue après une coupure" if s.last["approximatif"] else ""), True
        return "Cube résolu, à toi de le mélanger", False

    def scramble_markup(self):
        s, sc = self.session, self.scramble
        colors = self.colors
        parts = []
        for i, move in enumerate(sc.moves):
            move = GLib.markup_escape_text(move)
            if s.calibrated and not sc.off and not s.running and i < sc.done:
                move = f"<span foreground='{colors['good']}'>{move}</span>"
            elif s.calibrated and not sc.off and not s.running and i == sc.done:
                move = f"<b><u>{move}</u></b>"
            parts.append(move)
        half = (len(parts) + 1) // 2
        return "   ".join(parts[:half]) + "\n" + "   ".join(parts[half:])

    def show_mix(self):
        s, mix = self.session, self.mix
        active = s.calibrated and s.connected
        # Vert tant que le chrono est débloqué, même si le score redescend un peu sous le seuil.
        name, tone = (("good", "vert") if mix.unlocked else ("warn", "orange") if mix.score >= ORANGE else ("bad", "rouge"))
        if s.running:
            text = "Chrono en cours"
        elif not active:
            text = "En attente du cube"
        else:
            text = "Prêt — chrono débloqué" if mix.unlocked else "Continue à mélanger"
        self.verdict.set_label(text)
        self.verdict.set_css_classes(["verdict", tone if active and not s.running else "discret"])
        self.percent.set_label(f"{mix.score} %")
        self.percent.set_css_classes(["score", tone if active else "discret"])
        self.gauge.show(mix.score, rgb(self.colors[name + "_bar"]), rgb(self.colors["line"]), rgb(self.colors["text"]))
        ready = self.can_start
        self.cube_card.set_css_classes(["carte", "direct"] + (["pret"] if ready else []))
        self.check.set_reveal_child(ready)
        self.main_button.set_tooltip_text(None if s.running or ready else self.status_text()[0])

    def refresh(self):
        s = self.session
        if s.calibrated and s.state and not s.running:
            self.scramble.follow(s.state)
        ok = self.status == "ready"
        self.link_label.set_label("● " + STATUS[self.status])
        self.link_label.set_css_classes(["point", "ok"] if ok else ["point"])
        self.battery_label.set_label("" if self.battery is None else f"Pile {self.battery} %")
        if s.running and not s.connected:
            self.alert.set_label("Coupure du cube : le chrono continue, reconnexion en cours…")
        elif self.battery is not None and self.battery <= 30:
            self.alert.set_label(f"Pile du cube faible ({self.battery} %) : change-la, cela peut causer des coupures")
        else:
            self.alert.set_label("")

        if not s.running:
            self.show_time(s.elapsed)
        text, ready = self.status_text()
        self.state_label.set_label(text)
        self.state_label.set_css_classes(["etat", "pret"] if ready else ["etat"])
        self.scramble_label.set_markup(self.scramble_markup())

        self.main_button.set_label("J'ai fini" if s.running else "Démarrer")
        self.main_button.set_sensitive(s.running or self.can_start)
        for b in (self.plus_button, self.dnf_button, self.scramble_button):
            b.set_visible(not s.running)
        self.cancel_button.set_visible(s.running)
        self.solved_button.set_visible(not s.running)
        self.arm_button.set_visible(not s.running)
        self.arm_button.set_label("Annuler le départ" if self.armed else "Cube mélangé")
        self.arm_button.set_sensitive(self.armed or self.can_start)
        self.arm_button.set_css_classes(["b", "principal"] if self.armed else ["b"])
        self.solved_button.set_sensitive(s.connected)
        # Mise en avant tant que le cube n'a pas appris l'état résolu.
        self.solved_button.set_css_classes(["b"] if s.calibrated or not s.connected else ["b", "principal"])
        self.show_mix()
        self.area.queue_draw()

    def refresh_times(self):
        solves = self.visible_solves()
        record = best(solves)
        short = fewest(solves)
        numbers = {id(s): i for i, s in enumerate(solves, 1)}      # numéro de partie, dans l'ordre où elles ont été jouées
        for (_, number, _), text in zip(self.stats, (
                fmt(value(record)) if record else "–", str(short["mouvements"]) if short else "–", str(len(solves)),
                fmt(overall(solves)), fmt(average(solves, 5)), fmt(average(solves, 15)))):
            number.set_label(text)
        for text, n in zip(self.average_moves, (None, 5, 15)):
            moves = average_moves(solves, n)
            text.set_label("– coups" if moves is None else f"{moves:.1f} coups".replace(".", ","))
        for (card, _, title), name, solve in zip(self.stats, ("MEILLEUR TEMPS", FEWEST), (record, short)):
            card.set_css_classes(["carte", "stat"] + (["record"] if solve else []))
            title.set_label(f"{name} #{numbers[id(solve)]}" if solve else name)
        self.plus_button.set_sensitive(bool(solves))
        self.dnf_button.set_sensitive(bool(solves))
        self.export_button.set_sensitive(bool(solves))
        order = ranked(solves)
        shown = order[:ROWS] + [s for s in order[ROWS:] if s is solves[-1]]     # la dernière partie reste visible
        self.times_title.set_label(self.view.upper() + (f" — LES {ROWS} MEILLEURS" if len(solves) > ROWS else ""))
        self.times.remove_all()
        podium = {id(s): medal for s, medal in zip(medals(solves), MEDALS)}
        for solve in shown:
            row = self.time_row(numbers[id(solve)], solve, podium.get(id(solve)), solve is short, solve is solves[-1])
            self.times.append(row)
            left = self.blink_until - time.monotonic()
            if solve is self.fresh and left > 0:
                row.add_css_class("clignote")
                GLib.timeout_add(int(left * 1000), lambda row=row: (row.remove_css_class("clignote"), False)[1])
                # Une fois la liste mise en page, sinon la ligne n'a pas encore de place.
                GLib.timeout_add(100, lambda row=row: (row.get_parent() and self.times_scroll.get_child().scroll_to(row), False)[1])

    def time_row(self, number, solve, medal, short, last):
        penalty = solve.get("penalite")
        text = f"#{number} · " + ("≈ " if solve["approximatif"] else "") + fmt(value(solve))
        first = box(label(text + (" (+2)" if penalty == "+2" else "")), vertical=False, spacing=8)
        d = solve["date"]
        first.set_tooltip_text(f"{d[8:10]}/{d[5:7]}/{d[:4]} à {d[11:16]}"
                               + (", arrêté à la main" if solve.get("manuel") else "")
                               + (", avec coupure du cube" if solve["coupure"] else ""))
        record = medal is MEDALS[0]
        if medal:
            first.append(label(str(MEDALS.index(medal) + 1), "medaille", medal[0], valign=Gtk.Align.CENTER, tooltip_text=medal[1]))
        notes = [label(text, "note", *classes) for text, classes, wanted in
                 (("Moins de coups", ("record",), short), ("Dernière partie", (), last)) if wanted]
        if notes:
            first = box(first, box(*notes, vertical=False, spacing=8))
        first = box(first, label(points_text(solve), "points", xalign=0, tooltip_text=
                                 "Score sur 1000 : le temps et le nombre de coups, multipliés par le % de mélange du cube"))
        # Après une coupure, des mouvements manquent : le total est un minimum et la vitesse serait fausse.
        moves = f"{solve['mouvements']}+" if solve["coupure"] else str(solve["mouvements"])
        speed = "–" if solve["coupure"] or not solve["temps"] else \
            f"{solve['mouvements'] / solve['temps']:.2f}".replace(".", ",")
        delete = Gtk.Button(icon_name="user-trash-symbolic", css_classes=["nu"], tooltip_text="Supprimer ce temps")
        delete.connect("clicked", lambda *_: (self.session.delete(solve), self.refresh_times(), self.refresh()))
        line = self._columns(first, moves, speed, delete)
        line.add_css_class("ligne")
        return Gtk.ListBoxRow(child=line, activatable=False, focusable=False, css_classes=["record"] if record else [])


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.window = self.link = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        for number in (signal.SIGINT, signal.SIGTERM):
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, number, lambda: (self.quit(), False)[1])

    def do_shutdown(self):
        if self.link:
            self.link.close()
        Adw.Application.do_shutdown(self)

    def do_activate(self):
        if self.window is None:
            Gtk.Window.set_default_icon_name(APP_ID)
            from ble import CubeLink
            self.link = CubeLink(lambda *event: GLib.idle_add(self.window.on_event, *event))
            self.window = Window(self, Session(), self.link.reset_solved)
            self.link.start()
        self.window.present()


if __name__ == "__main__":
    if "--version" in sys.argv:
        print(f"Cubissimo {VERSION}")
        sys.exit()
    DATA.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", handlers=[
        logging.StreamHandler(),
        RotatingFileHandler(DATA / "journal.log", maxBytes=2_000_000, backupCount=1)])
    sys.exit(App().run(sys.argv))

