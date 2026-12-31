"""Letter Invasion, a game of falling words.

Scoring: 10 points for a word's first letter, 20 for the second and
so on; a miss costs 10; Firecrackers are worth 50; a Mail Coach counts double.
"""
import datetime
import random

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Graphene, Gtk, Pango

from .course import LETTERS
from .pages import char_of
from .widgets import accent, draw_text, error_colour, faded, rgba

LIVES = 5
STARTS = 9                                          # a game may begin at any round up to this


def word_score(word):
    return sum(10 * (i + 1) for i in range(len(word)))


class Invader:
    def __init__(self, word, x, y, vx, vy, kind="word"):
        self.word, self.x, self.y, self.vx, self.vy, self.kind = word, x, y, vx, vy, kind
        self.typed = 0

    @property
    def progress(self):
        """How much of its way it has gone, 0 to 1; Mail Coaches come from either side."""
        return self.y if self.kind != "coach" else self.x if self.vx > 0 else 1 - self.x

    @property
    def points(self):
        return 50 if self.kind == "firecracker" else word_score(self.word) * (2 if self.kind == "coach" else 1)


class Battle:
    """Rules only; positions run from 0 to 1 in both directions."""

    def __init__(self, writer, say=lambda _event: None, rng=None, start=1):
        self.writer, self.say, self.rng = writer, say, rng or random.Random()
        self.score = self.hits = self.misses = 0
        self.lives, self.round = LIVES, start - 1
        self.words = []
        self.next_round()

    def next_round(self):
        self.round += 1
        self.invaders, self.target = [], None
        self.to_come = 10 + 4 * self.round
        self.wait = 0.5
        self.round_hits = self.round_misses = 0

    def _word(self):
        while not self.words:
            raw = self.writer.plain(40)               # only keys the student has met
            self.words = [x for x in raw.replace(";", " ").split() if x and len(x) < 16]
        return self.words.pop(0)

    def _known_keys(self):
        return [c for c in LETTERS if c in self.writer.known]

    def _spawn(self):
        speed = 0.045 + 0.012 * self.round
        special = any(i.kind != "word" for i in self.invaders)     # one at a time: each has its own tune
        roll = self.rng.random()
        if self.round >= 3 and roll < .12 and not special:
            x, vx = self.rng.choice(((0.0, speed), (1.0, -speed)))     # crosses as slowly as a word falls
            return Invader(self._word(), x, 0.05, vx, 0, "coach")
        if self.round >= 2 and roll < .32 and not special:
            return Invader(self.rng.choice(self._known_keys()), self.rng.random(), 0, 0, speed * 2.2, "firecracker")
        return Invader(self._word(), self.rng.random(), 0, 0, speed * self.rng.uniform(.85, 1.15))

    def tick(self, dt):
        """Advance; returns "over", "round" (cleared) or None."""
        self.wait -= dt
        if self.to_come and self.wait <= 0 and len(self.invaders) < 4 + self.round:
            self.invaders.append(self._spawn())
            if self.invaders[-1].kind != "word":
                self.say(self.invaders[-1].kind)
            self.to_come -= 1
            self.wait = max(.7, 2.4 - .22 * self.round)
        for i in list(self.invaders):
            i.x += i.vx * dt
            i.y += i.vy * dt
            if i.kind == "coach" and i.progress >= 1:       # escaped, no harm done
                self._remove(i)
            elif i.y >= 1:
                self._remove(i)
                self.say("landed")
                self.lives -= 1
                if self.lives <= 0:
                    return "over"
        return "round" if not self.to_come and not self.invaders else None

    def _remove(self, i):
        self.invaders.remove(i)
        if i.kind != "word":
            self.say("quiet")
        if self.target is i:
            self.target = None

    def type(self, c):
        """Returns True for a hit."""
        if not self.target:
            fits = [i for i in self.invaders if i.word[0] == c]
            self.target = max(fits, key=lambda i: i.progress, default=None)
        t = self.target
        if not t or t.word[t.typed] != c:
            self.misses += 1
            self.round_misses += 1
            self.score = max(0, self.score - 10)
            self.say("miss")
            return False
        t.typed += 1
        self.hits += 1
        self.round_hits += 1
        if t.typed == len(t.word):
            self.score += t.points
            self._remove(t)
            self.say("hit")
        return True

    def release(self):
        if self.target:
            self.target.typed = 0
            self.target = None

    @property
    def round_accuracy(self):
        n = self.round_hits + self.round_misses
        return 100 * self.round_hits // n if n else 0

    def bonus(self):
        b = self.round_accuracy * 5 if self.round_accuracy >= 80 else 0
        self.score += b
        return b


class Sky(Gtk.Widget):
    __gtype_name__ = "InvaderSky"

    def __init__(self):
        super().__init__(hexpand=True, vexpand=True)
        self.battle, self.odd = None, False
        self.set_overflow(Gtk.Overflow.HIDDEN)
        self.update_property([Gtk.AccessibleProperty.LABEL], ["Falling words"])

    def do_measure(self, orientation, _for):
        n = 320 if orientation == Gtk.Orientation.HORIZONTAL else 260
        return n, n * 2, -1, -1

    def do_snapshot(self, snap):
        w, h, ink = self.get_width(), self.get_height(), self.get_color()
        ground = h - 14
        red, blue = error_colour(), accent()
        if self.get_root().has_css_class("deep") and ink.red > .9:      # white words on a strong colour
            red, blue = rgba("#ffd0c8"), rgba("#ffe27a")
        # GTK repaints only what has changed, but letters between pixels reach a little beyond the area it
        # allows them, and would leave streaks. An unseen sheet that is always new has it repaint everything.
        self.odd = not self.odd
        unseen = rgba("rgba(255,255,255,0)" if self.odd else "rgba(0,0,0,0)")
        snap.append_color(unseen, Graphene.Rect().init(0, 0, w, h))
        snap.append_color(faded(ink, .3), Graphene.Rect().init(0, ground, w, 2))
        if not self.battle:
            return
        for i in self.battle.invaders:
            lay = self.create_pango_layout(i.word)
            f = Pango.FontDescription("monospace bold")
            f.set_absolute_size((26 if i.kind == "firecracker" else 20) * Pango.SCALE)
            lay.set_font_description(f)
            tw, th = lay.get_pixel_size()
            if i.kind == "coach":
                x, y = -tw + i.x * (w + tw), 10
            else:
                x, y = 8 + i.x * max(0, w - tw - 16), i.y * (ground - th)
            colour = {"word": ink, "firecracker": red, "coach": blue}[i.kind]
            if i is self.battle.target:
                snap.append_color(faded(blue, .22), Graphene.Rect().init(x - 5, y - 2, tw + 10, th + 4))
            if i.kind == "coach":
                snap.append_color(faded(blue, .6), Graphene.Rect().init(x, y + th + 2, tw, 2))
            draw_text(snap, lay, x, y, faded(colour, .3) if i.typed else colour)
            if i.typed:
                rest = i.word[i.typed:]
                lay.set_text(rest, -1)
                draw_text(snap, lay, x + tw * i.typed / len(i.word), y, colour)


INTRO = [
    ("For years the letters sat quietly in the Great Library, being misspelled. Tonight they have had "
     "enough. They have broken out of the dictionary, banded together into words, and are dropping on the "
     "town to turn every sign, story and shopping list into nonsense."),
    ("You are the night typist, and the only one awake. Type a word to send it back to its page before it "
     "lands. Each one that gets through costs a shield, and the library has five."),
    ("A word's first letter is worth 10 points, the second 20, the third 30, and so on. "
     "Every typo costs 10 points.")]
NEWS = {
    2: "The letters have found the fireworks cupboard! Firecrackers are single letters with a lit fuse. They "
       "fall fast, and putting one out is worth 50 points.",
    3: "Help is on its way, but not for you. Mail Coaches are galloping across the sky with fresh letters, "
       "to a tune of their own. Stop one before it gets away for double the word's points.",
    4: "The town is waking up. Somebody has already found a street sign that says POTS instead of STOP. "
       "Keep typing!",
    5: "The vowels are tired and want to go home. The consonants won't hear of it, and are coming down "
       "faster than ever."}
MORE_NEWS = "Another shelf of the library has emptied itself into the sky. The invasion goes on!"


class GamePage(Adw.NavigationPage):
    def __init__(self, app):
        super().__init__(title="Letter Invasion")
        self.app, self.course = app, app.course
        view = Adw.ToolbarView(css_classes=["content-panel"], overflow=Gtk.Overflow.HIDDEN)
        header = Adw.HeaderBar()
        self.heading = Adw.WindowTitle(title="Letter Invasion")
        header.set_title_widget(self.heading)
        view.add_top_bar(header)
        self.sky = Sky()
        self.status = Gtk.Label(css_classes=["numeric", "heading"], margin_top=8, margin_bottom=8)
        game = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        game.append(self.status)
        game.append(self.sky)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.panel = Adw.StatusPage()
        self.button = Gtk.Button(halign=Gtk.Align.CENTER, css_classes=["pill", "suggested-action"])
        self.button.connect("clicked", lambda _b: self.go())
        self.rounds = Adw.ToggleGroup(halign=Gtk.Align.CENTER, homogeneous=True, css_classes=["rounds"],
                                      tooltip_text="Or press a number")
        for n in range(1, STARTS + 1):
            self.rounds.add(Adw.Toggle(name=str(n), label=str(n)))
        self.rounds.set_active_name(str(min(STARTS, max(1, self.course.start_round))))
        self.rounds.connect("notify::active-name", lambda *_a: self._chosen())
        self.hint = Gtk.Label(css_classes=["dim-label"], wrap=True, justify=Gtk.Justification.CENTER)
        self.chooser = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for w in (Gtk.Label(label="Start at round", css_classes=["heading"]), self.rounds, self.hint):
            self.chooser.append(w)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        box.append(self.chooser)
        box.append(self.button)
        self.panel.set_child(box)
        self.stack.add_child(self.panel)
        self.stack.add_child(game)
        self.game = game
        view.set_content(self.stack)
        self.set_child(view)
        self.set_focusable(True)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)
        self.connect("hidden", lambda _p: self._stop())
        self.connect("shown", lambda _p: self.button.grab_focus())
        self.tick_id, self.last = 0, None
        self.new_game()

    def _say(self, event):
        self.app.speaker.hush() if event == "quiet" else self.app.speaker.play(event)

    def new_game(self):
        self._panel("Letter Invasion", "\n\n".join(INTRO), "", self._begin, True)

    @property
    def start(self):
        return int(self.rounds.get_active_name())

    def _chosen(self):
        n = self.start
        self.hint.set_text("Falling words" if n == 1 else "Falling words and Firecrackers" if n == 2 else
                           "Falling words, Firecrackers and Mail Coaches" + (", at full tilt" if n > 6 else ""))
        self.button.set_label(f"Begin Round {n}")

    def _panel(self, title, text, label, go, choose=False):
        self._stop()
        self.chooser.set_visible(choose)
        self.panel.set_title(title)
        self.panel.set_description(text)
        self.button.set_label(label)
        if choose:
            self._chosen()
        self.go = go
        self.stack.set_visible_child(self.panel)
        self.button.grab_focus()

    def play(self):
        self.stack.set_visible_child(self.game)
        self.grab_focus()
        self.last = None
        self.tick_id = self.sky.add_tick_callback(self._tick)

    def _stop(self):
        self.app.speaker.hush()
        if self.tick_id:
            self.sky.remove_tick_callback(self.tick_id)
            self.tick_id = 0

    def _tick(self, _w, clock):
        now = clock.get_frame_time() / 1e6
        dt = min(.1, now - self.last) if self.last else 0
        self.last = now
        b = self.battle
        what = b.tick(dt)
        self.heading.set_subtitle(f"Round {b.round}")
        self.status.set_text(f"Score {b.score}      Shields {'●' * b.lives}{'○' * (LIVES - b.lives)}")
        self.sky.queue_draw()
        if what == "round":
            self.tick_id = 0
            self._round_over()
            return False
        if what == "over":
            self.tick_id = 0
            self._game_over()
            return False
        return True

    def _round_over(self):
        b = self.battle
        text = (f"Hits: {b.round_hits}     Misses: {b.round_misses}     Accuracy: {b.round_accuracy}%\n"
                f"Accuracy bonus: {b.bonus()}\nScore: {b.score}")
        n = b.round
        b.next_round()
        news = NEWS.get(b.round, MORE_NEWS)
        self._panel(f"Round {n} Complete", f"{text}\n\n{news}", f"Begin Round {b.round}", self.play)

    def _game_over(self):
        b, c = self.battle, self.course
        if b.score:
            c.scores.append({"score": b.score, "round": b.round, "date": datetime.date.today().isoformat()})
            c.scores = sorted(c.scores, key=lambda s: -s["score"])[:10]
            c.save()
            self.app.refresh()
        total = b.hits + b.misses
        self._panel("The Letters Have Landed", "The town will be reading nonsense by breakfast. "
                    f"The library needs its night typist back!\n\nScore: {b.score}\nRound: {b.round}\n"
                    f"Accuracy: {100 * b.hits // total if total else 0}%", "", self._begin, True)

    def _begin(self):
        if self.course.start_round != self.start:
            self.course.start_round = self.start
            self.course.save()
        self.course.prepare()
        self.battle = self.sky.battle = Battle(self.course.writer, self._say, start=self.start)
        self.play()

    def _key(self, _c, keyval, _code, state):
        if state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK):
            return False
        if keyval == Gdk.KEY_Escape:
            self.app.nav.pop()
            return True
        if self.stack.get_visible_child() is not self.game:
            if self.chooser.get_visible() and char_of(keyval) in list("123456789"):
                self.rounds.set_active_name(char_of(keyval))
                return True
            return False
        c = char_of(keyval)
        if c in ("\b", "\n", " "):
            self.battle.release()
        elif c:
            self.battle.type(c)
        return bool(c)
