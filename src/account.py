"""Synchronisation en arrière-plan et fenêtre du compte en ligne."""
import json
import logging
import os
import queue
import sys
import threading
import time

from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango

import signin
from cloud import CloudError, Offline

log = logging.getLogger("cube.compte")
QUIET = 60            # secondes entre deux synchronisations quand la fenêtre revient au premier plan


class Syncer:
    """Exécute les demandes au compte une par une, hors du fil de l'interface."""

    def __init__(self, cloud, session, on_merged, on_status):
        self.cloud, self.session, self.on_merged, self.on_status = cloud, session, on_merged, on_status
        self.jobs, self.pending, self.last, self.status = queue.SimpleQueue(), False, None, ""
        self.wanted = False
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self):
        while True:
            action, done = self.jobs.get()
            try:
                result, error = action(), None
            except CloudError as e:
                result, error = None, e
            except Exception:                    # réponse imprévue : l'application doit continuer
                log.exception("compte")
                result, error = None, CloudError("Erreur imprévue, nouvel essai plus tard")
            GLib.idle_add(done, result, error)

    def run(self, action, done):
        self.jobs.put((action, lambda *answer: (done(*answer), False)[1]))

    def request(self):
        """À appeler quand quelque chose a pu changer, ici ou en ligne."""
        if not self.cloud.email:
            return
        if self.pending:
            self.wanted = True
            return
        self.pending, self.wanted = True, False
        self._tell("Synchronisation…")
        # Une copie : l'interface peut modifier les temps pendant l'envoi.
        document = json.loads(json.dumps(self.session.document()))

        def action():
            merged = self.cloud.exchange(document["resolutions"], document["supprimes"])
            try:
                self.cloud.load_profile()
            except CloudError as e:              # le nom et la photo peuvent attendre
                log.info("profil : %s %s", e, e.code)
            return merged
        self.run(action, self._done)

    def refresh(self):
        if self.last is None or time.monotonic() - self.last > QUIET:
            self.request()

    def _done(self, document, error):
        self.pending, self.last = False, time.monotonic()
        if error:
            log.info("synchronisation : %s %s", error, error.code)
            self._tell("Hors ligne, envoi plus tard" if isinstance(error, Offline) else str(error))
        elif self.cloud.email:                   # sinon déconnecté pendant l'échange
            known = {s.get("session") for s in self.session.solves}
            if self.session.absorb(document):
                self.on_merged({s["session"] for s in self.session.solves if s.get("session")} - known)
            self._tell("Scores synchronisés")
        if self.wanted:
            self.request()

    def _tell(self, text):
        self.status = text
        self.on_status()

    def signed_out(self):
        self._tell("")


def browse(address):
    """Ouvre le navigateur. La version portable ne doit pas lui imposer ses propres bibliothèques."""
    context = Gio.AppLaunchContext()
    if getattr(sys, "frozen", False):
        for name in ("GDK_PIXBUF_MODULE_FILE", "GIO_MODULE_DIR", "GI_TYPELIB_PATH", "GTK_DATA_PREFIX", "GTK_EXE_PREFIX",
                     "GTK_PATH", "LD_LIBRARY_PATH", "PANGO_LIBDIR", "PANGO_SYSCONFDIR"):
            context.unsetenv(name)
        if "LD_LIBRARY_PATH_ORIG" in os.environ:
            context.setenv("LD_LIBRARY_PATH", os.environ["LD_LIBRARY_PATH_ORIG"])
    try:
        Gio.AppInfo.launch_default_for_uri(address, context)
    except GLib.Error as e:
        raise CloudError("Impossible d'ouvrir le navigateur") from e


def avatar(cloud, size):
    """La photo du compte, ou ses initiales."""
    image = Adw.Avatar(size=size, text=cloud.name or "", show_initials=True)
    if cloud.photo:
        try:
            image.set_custom_image(Gdk.Texture.new_from_filename(str(cloud.photo)))
        except GLib.Error as e:
            log.info("photo illisible : %s", e)
    return image


class AccountDialog(Adw.Dialog):
    def __init__(self, syncer, button, label, box, identify=signin.identify):
        super().__init__(title="Compte en ligne", content_width=420)
        self.syncer, self.cloud, self.button, self.label, self.box = syncer, syncer.cloud, button, label, box
        self.identify = identify
        self.cancelled = threading.Event()
        self.connect("closed", lambda *_: self.cancelled.set())
        self.show_page()

    def show_page(self):
        self.message = self.label("", "discret", wrap=True, xalign=0, visible=False)
        self.actions = self.box(spacing=12)
        page = self._signed_in() if self.cloud.email else self._signed_out()
        self.stop = self.button("Annuler", self.cancelled.set, visible=False)
        page = self.box(*page, self.message, self.actions, self.stop, spacing=12, margin_top=6, margin_bottom=24,
                        margin_start=24, margin_end=24)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)

    def _signed_out(self):
        self.status = None
        self.actions.append(self.button("Continuer avec Google", self.sign_in, "principal"))
        return self.label("Retrouve tes temps sur tous tes appareils. Ceux de cet ordinateur seront ajoutés à ton compte.\n\n"
                          "Le choix du compte se fait dans ton navigateur.", wrap=True, xalign=0),

    def _signed_in(self):
        self.status = self.label(self.syncer.status, "discret", wrap=True, xalign=0)
        for button in (self.button("Synchroniser maintenant", self.syncer.request, "principal"),
                       self.button("Se déconnecter", self.sign_out),
                       self.button("Supprimer le compte en ligne", self.ask_delete)):
            self.actions.append(button)
        self.identity = Adw.Bin()
        self.show_identity()
        return self.identity, self.status

    def show_identity(self):
        lines = [self.label(self.cloud.name, "nom", xalign=0, ellipsize=Pango.EllipsizeMode.END)]
        if self.cloud.name != self.cloud.email:
            lines.append(self.label(self.cloud.email, "discret", xalign=0, ellipsize=Pango.EllipsizeMode.END))
        self.identity.set_child(self.box(avatar(self.cloud, 56), self.box(*lines, valign=Gtk.Align.CENTER), vertical=False, spacing=14))

    def on_status(self):
        if self.status:
            self.status.set_label(self.syncer.status)
            if self.cloud.email:
                self.show_identity()

    def tell(self, text, failed=False):
        self.message.set_css_classes(["erreur" if failed else "discret"])
        self.message.set_label(text)
        self.message.set_visible(bool(text))

    def _run(self, action, success, browser=True):
        """Bloque les boutons pendant l'échange, puis affiche l'erreur ou appelle success."""
        self.cancelled.clear()
        self.actions.set_sensitive(False)
        self.stop.set_visible(browser)
        self.tell("Choisis ton compte dans le navigateur…" if browser else "")

        def done(_result, error):
            self.actions.set_sensitive(True)
            self.stop.set_visible(False)
            self.tell(str(error) if error else "", failed=bool(error))
            if not error:
                success()
        self.syncer.run(action, done)

    def _google(self):
        return self.identify(browse, self.cancelled)

    def sign_in(self):
        def success():
            self.show_page()
            self.syncer.request()
        self._run(lambda: self.cloud.sign_in(*self._google()), success)

    def sign_out(self):
        self._run(self.cloud.sign_out, self._left, browser=False)

    def ask_delete(self):
        dialog = Adw.AlertDialog(heading="Supprimer le compte en ligne ?", close_response="non", body=
                                 "Les temps en ligne seront effacés. Ceux de tes appareils restent. "
                                 "Google te demandera de confirmer ton compte.")
        dialog.add_response("non", "Annuler")
        dialog.add_response("oui", "Supprimer")
        dialog.set_response_appearance("oui", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", lambda _, r: r == "oui" and self.delete())
        dialog.present(self)

    def delete(self):
        self._run(lambda: self.cloud.delete_account(*self._google()), self._left)

    def _left(self):
        self.syncer.signed_out()
        self.show_page()
