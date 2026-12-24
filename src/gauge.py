"""Jauge de mélange, et anneau qui se propage autour du cube quand le chrono se débloque."""
import math

from gi.repository import Adw, Gdk, Gtk

SMOOTH, RING = 250, 600       # durées en ms


def rgb(text):
    color = Gdk.RGBA()
    color.parse(text)
    return color.red, color.green, color.blue


class Gauge(Gtk.DrawingArea):
    def __init__(self, mark):
        super().__init__(content_height=22, hexpand=True, accessible_role=Gtk.AccessibleRole.METER)
        self.update_property([Gtk.AccessibleProperty.LABEL, Gtk.AccessibleProperty.VALUE_MIN,
                              Gtk.AccessibleProperty.VALUE_MAX], ["Mélange", 0.0, 100.0])
        self.mark = mark
        self.track = self.line = self.color = (0.5, 0.5, 0.5)
        self.shown = self.goal = 0.0
        self.start = self.target = (self.shown, self.color)
        self.set_draw_func(self.draw)
        self.motion = Adw.TimedAnimation.new(self, 0, 1, SMOOTH, Adw.CallbackAnimationTarget.new(self._step))

    def _step(self, t):
        (a, old), (b, new) = self.start, self.target
        self.shown = a + (b - a) * t
        self.color = tuple(x + (y - x) * t for x, y in zip(old, new))
        self.queue_draw()

    def show(self, value, color, track, line):
        self.track, self.line = track, line
        self.queue_draw()
        if (value, color) == self.target:
            return
        self.update_property([Gtk.AccessibleProperty.VALUE_NOW], [float(value)])
        self.start, self.target = (self.shown, self.color), (value, color)
        self.motion.reset()
        self.motion.play()

    def draw(self, _area, cr, width, height):
        thick, y = 12, height / 2
        cr.set_line_cap(1)
        cr.set_line_width(thick)
        for end, color in ((width - thick / 2, self.track), (thick / 2 + (width - thick) * self.shown / 100, self.color)):
            if color is self.color and self.shown <= 0:
                break
            cr.set_source_rgb(*color)
            cr.move_to(thick / 2, y)
            cr.line_to(end, y)
            cr.stroke()
        cr.set_source_rgb(*self.line)
        cr.rectangle(thick / 2 + (width - thick) * self.mark / 100 - 1.5, 0, 3, height)
        cr.fill()


class Ring(Gtk.DrawingArea):
    """Posé par-dessus la carte, centré sur un autre élément. Laisse passer les clics."""

    def __init__(self, around):
        super().__init__(can_target=False, can_focus=False, visible=False)
        self.around, self.color, self.t = around, (0, 0, 0), 0.0
        self.set_draw_func(self.draw)
        self.motion = Adw.TimedAnimation.new(self, 0, 1, RING, Adw.CallbackAnimationTarget.new(self._step))
        self.motion.connect("done", lambda *_: self.set_visible(False))

    def _step(self, t):
        self.t = t
        self.queue_draw()

    def play(self, color):
        self.color = color
        self.set_visible(True)
        self.motion.reset()
        self.motion.play()

    def draw(self, _area, cr, width, height):
        ok, box = self.around.compute_bounds(self)
        if not ok:
            return
        cr.set_source_rgba(*self.color, 1 - self.t)
        cr.set_line_width(8 - 5 * self.t)
        cr.arc(box.get_x() + box.get_width() / 2, box.get_y() + box.get_height() / 2,
               box.get_height() * (.4 + .4 * self.t), 0, 2 * math.pi)
        cr.stroke()
