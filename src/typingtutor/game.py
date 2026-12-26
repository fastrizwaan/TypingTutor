"""Moth Watch: moths carry words towards your lamps, and typing a word sends its moth home.

A word is worth its length squared. Every ten keys without a slip add one to the bonus that
multiplies it, up to four; a slip takes the bonus away. A firefly rises from the grass now and then
and relights a lamp if you catch it. From the third night slow hawkmoths bring long words, or
two words at once for those who switch that on.
"""
import datetime
import math
import random

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Graphene, Gtk, Pango

from .pages import char_of
from .widgets import accent, draw_text, error_colour, faded, fill_round, rgba

LAMPS = 4
STREAK = 10
BEST_BONUS = 4


class Moth:
    """`x` and `height` run from 0 to 1; a moth at height 0 has reached the lamps."""

    def __init__(self, word, x, speed, kind="moth", sway=0.0):
        self.word, self.home_x, self.speed, self.kind, self.sway = word, x, speed, kind, sway
        self.height = 0.0 if kind == "firefly" else 1.0
        self.age, self.typed = 0.0, 0

    @property
    def x(self):
        return min(1, max(0, self.home_x + self.sway * math.sin(self.age * 1.7)))

    @property
    def worth(self):
        return len(self.word) ** 2


class Watch:
    """The rules, without any drawing. `say` is told what happens so it can be heard."""

    def __init__(self, writer, say=lambda _event: None, rng=None, phrases=False):
        self.writer, self.say, self.rng, self.phrases = writer, say, rng or random.Random(), phrases
        self.score = self.hits = self.slips = self.streak = 0
        self.lamps, self.night = LAMPS, 0
        self.next_night()

    @property
    def bonus(self):
        return min(BEST_BONUS, 1 + self.streak // STREAK)

    def next_night(self):
        self.night += 1
        self.moths, self.target = [], None
        self.waiting = 8 + 3 * self.night
        self.pause = .6
        self.night_hits = self.night_slips = 0

    def _word(self):
        w = self.writer
        if w.digits and self.rng.random() < .12:
            return "".join(self.rng.choices(w.digits, k=3))
        for _ in range(20):
            word = max(w.plain(1, w.target()).replace(";", " ").split(), key=len)
            # different first letters make it clear which moth is meant
            if len(word) < 13 and all(m.word[0] != word[0] for m in self.moths):
                break
        return word[:12]

    def _phrase(self):
        """What a hawkmoth brings: one long word, or two words if the student likes a challenge."""
        w = self.writer
        if not self.phrases:
            long = {t.lower() for slot in ("look", "thing", "creature", "food", "manner")
                    for part in w.candidates(slot) for _b, t in part if t.isalpha() and 8 <= len(t) <= 13}
            return self.rng.choice(sorted(long)) if long else self._word()
        if w.candidates("look") and w.candidates("thing"):
            return f"{w._word('look', '', '')} {w._word('thing', '', '')}".lower()
        return f"{self._word()} {self._word()}"

    def _send(self):
        r, special = self.rng.random(), any(m.kind != "moth" for m in self.moths)
        pace = .042 + .009 * self.night
        if not special and self.night >= 2 and self.lamps < LAMPS and r < .2:
            return Moth(self._word(), self.rng.uniform(.1, .9), .11, "firefly", .1)
        if not special and self.night >= 3 and r < .32:
            return Moth(self._phrase(), self.rng.random(), pace * .55, "hawkmoth", .04)
        return Moth(self._word(), self.rng.random(), pace * self.rng.uniform(.8, 1.2), sway=.06)

    def tick(self, dt):
        """Let time pass. Returns "morning" when the night is over, "dark" when the last lamp is out."""
        self.pause -= dt
        if self.waiting and self.pause <= 0 and len(self.moths) < 3 + self.night:
            m = self._send()
            self.moths.append(m)
            if m.kind != "moth":
                self.say(m.kind)
            self.waiting -= 1
            self.pause = max(.8, 2.6 - .2 * self.night)
        for m in list(self.moths):
            m.age += dt
            m.height += m.speed * dt * (1 if m.kind == "firefly" else -1)
            if m.kind == "firefly" and m.height >= 1:
                self._gone(m)
            elif m.height <= 0 and m.kind != "firefly":
                self._gone(m)
                self.lamps -= 1
                self.streak = 0
                self.say("dark")
                if not self.lamps:
                    return "dark"
        return "morning" if not self.waiting and not self.moths else None

    def _gone(self, m):
        self.moths.remove(m)
        if self.target is m:
            self.target = None
        if m.kind != "moth":
            self.say("hush")

    def type(self, c):
        """Type a character; True if it was wanted."""
        if not self.target:
            near = [m for m in self.moths if m.word[0] == c]
            self.target = min(near, key=lambda m: m.height / m.speed, default=None)
        m = self.target
        if not m or m.word[m.typed] != c:
            if c == " ":
                self.let_go()
                return False
            self.slips += 1
            self.night_slips += 1
            self.streak = 0
            self.say("slip")
            return False
        m.typed += 1
        self.hits += 1
        self.night_hits += 1
        self.streak += 1
        if m.typed == len(m.word):
            self.score += m.worth * self.bonus
            if m.kind == "firefly":
                self.lamps = min(LAMPS, self.lamps + 1)
            self._gone(m)
            self.say("shoo")
        return True

    def let_go(self):
        """Leave the present word for another."""
        if self.target:
            self.target.typed = 0
            self.target = None

    def night_accuracy(self):
        n = self.night_hits + self.night_slips
        return round(100 * self.night_hits / n) if n else 0


class Garden(Gtk.Widget):
    """Draws the watch: a dusky garden with lamps along the bottom."""
    __gtype_name__ = "MothGarden"

    def __init__(self):
        super().__init__(hexpand=True, vexpand=True, overflow=Gtk.Overflow.HIDDEN)
        self.watch = None
        self.update_property([Gtk.AccessibleProperty.LABEL], ["Moths carrying words"])

    def do_measure(self, orientation, _for):
        n = 320 if orientation == Gtk.Orientation.HORIZONTAL else 260
        return n, n * 2, -1, -1

    def do_snapshot(self, snap):
        w, h, ink = self.get_width(), self.get_height(), self.get_color()
        ground = h - 46
        snap.append_color(faded(ink, .06), Graphene.Rect().init(0, ground, w, h - ground))
        if not self.watch:
            return
        for i in range(LAMPS):
            x, lit = w * (i + .5) / LAMPS, i < self.watch.lamps
            if lit:
                fill_round(snap, x - 26, ground - 14, 52, 52, 26, rgba("rgba(248,196,60,.18)"))
            fill_round(snap, x - 9, ground + 3, 18, 22, 6, rgba("#e5a50a") if lit else faded(ink, .2))
            snap.append_color(faded(ink, .5), Graphene.Rect().init(x - 12, ground + 25, 24, 3))
        for m in self.watch.moths:
            lay = self.create_pango_layout(m.word)
            f = Pango.FontDescription("monospace bold")
            f.set_absolute_size((23 if m.kind == "hawkmoth" else 19) * Pango.SCALE)
            lay.set_font_description(f)
            tw, th = lay.get_pixel_size()
            wing = 13 + 3 * math.sin(m.age * 14)
            x, y = 34 + m.x * max(0, w - tw - 68), (1 - m.height) * (ground - th)
            colour = {"moth": ink, "hawkmoth": error_colour(), "firefly": rgba("#c88800")}[m.kind]
            for side in (x - 18, x + tw + 18):          # a wing each side of the word
                fill_round(snap, side - wing / 2, y + 2, wing, th - 4, wing / 2, faded(colour, .3))
            if m is self.watch.target:
                fill_round(snap, x - 5, y - 2, tw + 10, th + 4, 6, faded(accent(), .25))
            draw_text(snap, lay, x, y, faded(colour, .3) if m.typed else colour)
            if m.typed:
                lay.set_text(m.word[m.typed:], -1)
                draw_text(snap, lay, x + tw * m.typed / len(m.word), y, colour)


INTRO = ("It is a warm evening and you have been left in charge of the garden lamps. The moths would like a "
         "word. Several, in fact.\n\nType the word a moth is carrying and it will flutter off home. Long words "
         "are worth far more than short ones, and a run of ten keys without a slip raises your bonus.\n\n"
         "Changed your mind about a word? Press Space or Backspace to let it go.")
NEWS = {2: "If a lamp has gone out, look for a firefly rising from the grass. Catch it to light the lamp again.",
        3: "The hawkmoths have heard about you. They are slow, but they bring long words."}
QUIET = ("The moths are regrouping behind the shed.", "Somewhere, a moth is reading a dictionary.",
         "The snails send their regards.", "You have time for half a biscuit.")


class GamePage(Adw.NavigationPage):
    def __init__(self, app):
        super().__init__(title="Moth Watch")
        self.app, self.course = app, app.course
        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.heading = Adw.WindowTitle(title="Moth Watch")
        header.set_title_widget(self.heading)
        view.add_top_bar(header)
        self.garden = Garden()
        self.status = Gtk.Label(css_classes=["numeric", "heading"], margin_top=8, margin_bottom=8)
        self.game = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.game.append(self.status)
        self.game.append(self.garden)
        self.panel = Adw.StatusPage()
        self.button = Gtk.Button(halign=Gtk.Align.CENTER, css_classes=["pill", "suggested-action"])
        self.button.connect("clicked", lambda _b: self.go())
        self.panel.set_child(self.button)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_child(self.panel)
        self.stack.add_child(self.game)
        view.set_content(self.stack)
        self.set_child(view)
        self.set_focusable(True)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)
        self.connect("hidden", lambda _p: self._pause())
        self.connect("shown", lambda _p: self.button.grab_focus())
        self.ticking, self.last = 0, None
        self._new()
        self._panel("Moth Watch", INTRO, "Light the Lamps", self.play)

    def _new(self):
        self.course.prepare()
        self.watch = self.garden.watch = Watch(self.course.writer, self._say, phrases=self.course.phrases)

    def _say(self, event):
        self.app.speaker.hush() if event == "hush" else self.app.speaker.play(event)

    def _panel(self, title, text, label, go):
        self._pause()
        self.panel.set_title(title)
        self.panel.set_description(text)
        self.button.set_label(label)
        self.go = go
        self.stack.set_visible_child(self.panel)
        self.button.grab_focus()

    def play(self):
        self.stack.set_visible_child(self.game)
        self.grab_focus()
        self.last = None
        self.ticking = self.garden.add_tick_callback(self._tick)

    def _pause(self):
        self.app.speaker.hush()
        if self.ticking:
            self.garden.remove_tick_callback(self.ticking)
            self.ticking = 0

    def _tick(self, _w, clock):
        now = clock.get_frame_time() / 1e6
        what = self.watch.tick(min(.1, now - self.last) if self.last else 0)
        self.last = now
        w = self.watch
        self.heading.set_subtitle(f"Night {w.night}")
        self.status.set_text(f"Score {w.score}      Bonus ×{w.bonus}")
        self.garden.queue_draw()
        if not what:
            return True
        self.ticking = 0
        self._morning() if what == "morning" else self._dark()
        return False

    def _morning(self):
        w = self.watch
        self.app.speaker.play("morning")
        text = f"Score {w.score}     {w.night_accuracy()}% right     Lamps lit {w.lamps} of {LAMPS}"
        n = w.night
        w.next_night()
        self._panel(f"Morning {n}", f"{text}\n\n{NEWS.get(w.night) or random.choice(QUIET)}",
                    f"Night {w.night}", self.play)

    def _dark(self):
        w, c = self.watch, self.course
        self.app.speaker.play("finish")
        if w.score:
            c.scores.append({"score": w.score, "night": w.night, "date": datetime.date.today().isoformat()})
            c.scores = sorted(c.scores, key=lambda s: -s["score"])[:10]
            c.save()
            self.app.refresh()
        total = w.hits + w.slips
        self._panel("All the Lamps Are Out", f"Score {w.score}     Night {w.night}     "
                    f"{round(100 * w.hits / total) if total else 0}% right\n\nThe moths thank you for the literature.",
                    "Try Again", lambda: (self._new(), self.play()))

    def _key(self, _c, keyval, _code, state):
        if state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK):
            return False
        if keyval == Gdk.KEY_Escape:
            self.app.nav.pop()
            return True
        if self.stack.get_visible_child() is not self.game:
            return False
        c = char_of(keyval)
        if c in ("\b", "\n"):
            self.watch.let_go()
        elif c:
            self.watch.type(c.lower())
        return bool(c)
