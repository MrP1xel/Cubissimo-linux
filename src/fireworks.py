"""Feu d'artifice affiché par-dessus la fenêtre quand un record est battu."""
import math
import random
import time

from gi.repository import GLib, Gtk

BURSTS, SPARKS = 9, 60
RISE, LIFE = 0.55, 1.7        # durées de la montée et de l'explosion, en secondes


class Fireworks(Gtk.DrawingArea):
    def __init__(self, colors):
        super().__init__(can_target=False, can_focus=False, visible=False)   # laisse passer les clics
        self.colors, self.bursts, self.started, self.tick = colors, [], 0.0, None
        self.set_draw_func(self.draw)

    def start(self, bursts=BURSTS):
        self.stop()
        if not self.get_settings().get_property("gtk-enable-animations"):
            return                                       # animations désactivées sur l'ordinateur
        self.bursts = []
        for i in range(bursts):
            sparks = []
            for k in range(SPARKS):
                angle = 2 * math.pi * k / SPARKS + random.uniform(-.05, .05)
                speed = random.choice((1, 1, .6)) * random.uniform(.85, 1.1)
                sparks.append((math.cos(angle) * speed, math.sin(angle) * speed, random.uniform(.7, 1)))
            self.bursts.append(dict(at=i * .33, x=random.uniform(.12, .88), y=random.uniform(.15, .5),
                                    size=random.uniform(.8, 1.2), sparks=sparks,
                                    colors=random.sample(self.colors, 2)))
        self.started = time.monotonic()
        self.set_visible(True)
        self.tick = self.add_tick_callback(self.on_tick)

    def stop(self):
        if self.tick is not None:
            self.remove_tick_callback(self.tick)
            self.tick = None
        self.set_visible(False)

    def on_tick(self, *_):
        if time.monotonic() - self.started > self.bursts[-1]["at"] + RISE + LIFE:
            self.tick = None
            self.set_visible(False)
            return GLib.SOURCE_REMOVE
        self.queue_draw()
        return GLib.SOURCE_CONTINUE

    def draw(self, _area, cr, width, height):
        now = time.monotonic() - self.started
        unit = min(width, height)
        cr.set_line_cap(1)
        for b in self.bursts:
            t, x, y = now - b["at"], b["x"] * width, b["y"] * height
            if 0 <= t < RISE:                            # la fusée monte
                p = 1 - (1 - t / RISE) ** 2
                head = height + (y - height) * p
                cr.set_source_rgba(*b["colors"][0], .9)
                cr.set_line_width(3)
                cr.move_to(x, head)
                cr.line_to(x, min(height, head + unit * .06 * (1 - p) + 4))
                cr.stroke()
            elif RISE <= t < RISE + LIFE:                # les étincelles s'écartent, freinent et retombent
                t -= RISE
                reach = unit * .27 * b["size"]
                for i, (vx, vy, life) in enumerate(b["sparks"]):
                    left = 1 - t / (LIFE * life)
                    if left <= 0:
                        continue
                    a, z = 1 - math.exp(-3 * t), 1 - math.exp(-3 * max(0, t - .07))
                    fall, fall_z = unit * .07 * t * t, unit * .07 * max(0, t - .07) ** 2
                    cr.set_source_rgba(*b["colors"][i % 2], min(1, left * 1.6))
                    cr.set_line_width(1.5 + 2.5 * left)
                    cr.move_to(x + vx * reach * z, y + vy * reach * z + fall_z)
                    cr.line_to(x + vx * reach * a, y + vy * reach * a + fall)
                    cr.stroke()
