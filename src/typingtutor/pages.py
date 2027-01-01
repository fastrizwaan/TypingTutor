"""Pages for typing: lessons, tests, the keypad and the starting test."""
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk

from . import courses
from .course import DIGITS, FIRST, GROUPS, HOME_ROW, KEYS, MARKS, PAD_KEYS, Run, percent, wpm
from .widgets import KeyboardChart, TypingBox, finger_of, home_of
from .writer import wrap

HERE = Path(__file__).parent
WIDTH = 44                         # characters in a line of a lesson

FIRST_KEYS = [
    "Feel for the small bumps on F and J, and rest your first fingers there. Let the other fingers "
    "settle on the keys beside them. This is the home row, where every finger returns.",
    "The left hand goes first. Its little finger is on A, then S, D and F. Those four are enough for "
    "real words, and your thumb takes care of the spaces between them.",
    "Try to watch the screen instead of your hands. It feels slow for a day or two, and then it doesn't."]
CAPITALS = [
    "Your sentences have earned their capital letters.",
    "Whichever hand types the letter, let the other hand's little finger hold Shift down. For a capital D that means the right Shift, and for a capital J the left."]
HOME_KEYS = [
    "Feel for the small bumps on F and J, and rest your first fingers there. The other fingers settle on the keys "
    "beside them: A, S and D on the left, and K, L and the semicolon on the right.",
    "This is the home row. Every finger returns here after reaching for another key, and your thumbs take care of "
    "the spaces.",
    "Try to watch the screen instead of your hands. It feels slow for a day or two, and then it doesn't."]
KEYPAD = [
    "Rest three fingers of your right hand on 4, 5 and 6. The 5 has a small bump to find it by.",
    "Each finger looks after its own column, up and down. Every line finishes with Enter or +. If nothing "
    "happens, check that Num Lock is on."]


def stories():
    """Name -> text of the stories that come with the app."""
    return {p.stem.split(" ", 1)[1]: " ".join(p.read_text("utf-8").split())
            for p in sorted((HERE / "stories").glob("*.txt"))}


def simpler(text, course):
    """A story without the marks this student has not chosen."""
    if not course.double_quotes:
        text = text.replace('"', "'")
    if not course.colons:
        text = text.replace(":", " -").replace("!", ".")
    return text


def key_name(c):
    return c.upper() if c.isalpha() else c


def key_names(keys):
    return "   ".join(map(key_name, keys))


def char_of(keyval):
    if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_ISO_Enter):
        return "\n"
    if keyval == Gdk.KEY_BackSpace:
        return "\b"
    code = Gdk.keyval_to_unicode(keyval)
    return chr(code) if code >= 32 and code != 127 else ""


class TypingPage(Adw.NavigationPage):
    """The frame shared by everything you type into: a typing view and a message view."""
    hint = "Press Space or Enter at the end of a line, and Escape to leave."
    pad = False

    def __init__(self, app, name):
        super().__init__(title=name)
        self.app, self.course = app, app.course
        self.run, self.finished, self.after_message, self.quiet_until = None, None, None, 0
        view = Adw.ToolbarView(css_classes=["content-panel"], overflow=Gtk.Overflow.HIDDEN)
        header = Adw.HeaderBar(show_back_button=False)       # one that says what it does is easier to find
        leave = Gtk.Button(child=Adw.ButtonContent(icon_name="go-previous-symbolic", label="Leave"),
                           tooltip_text="Stop here and go back (Escape)", focus_on_click=False)
        leave.connect("clicked", lambda _b: self.close())
        header.pack_start(leave)
        self.heading = Adw.WindowTitle(title=name)
        header.set_title_widget(self.heading)
        view.add_top_bar(header)

        margins = dict(margin_top=18, margin_bottom=18, margin_start=18, margin_end=18, valign=Gtk.Align.CENTER,
                       orientation=Gtk.Orientation.VERTICAL)
        self.box = TypingBox()
        card = Gtk.Box(css_classes=["card"])
        card.append(self.box)
        self.note = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, css_classes=["title-4"])
        self.watch = Gtk.Label()
        self.result = Gtk.Label(css_classes=["numeric"])
        info = Gtk.Box(spacing=36, halign=Gtk.Align.CENTER)
        info.append(self.watch)
        info.append(self.result)
        self.keyboard = KeyboardChart(self.pad)
        hint = Gtk.Label(label=self.hint, wrap=True, justify=Gtk.Justification.CENTER,
                         css_classes=["dim-label", "caption"])
        typing = Gtk.Box(spacing=22, **margins)
        for w in (self.note, card, info, self.keyboard, hint):
            typing.append(w)
        self.message = Gtk.Box(spacing=18, **margins)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=120)
        self.typing_view = Adw.Clamp(child=typing, maximum_size=940)
        self.message_view = Adw.Clamp(child=self.message, maximum_size=620)
        self.stack.add_child(self.typing_view)
        self.stack.add_child(self.message_view)
        view.set_content(Gtk.ScrolledWindow(child=self.stack, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True))
        self.set_child(view)

        self.set_focusable(True)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)
        self.connect("shown", lambda _p: self.grab_focus())
        self.connect("hidden", lambda _p: (self.course.save(), app.refresh()))

    # -- input ----------------------------------------------------------------
    def _key(self, ctl, keyval, _code, state):
        if state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK):
            return False
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        c = char_of(keyval)
        if self.stack.get_visible_child() is self.message_view:
            if c and GLib.get_monotonic_time() < self.quiet_until:
                return True                   # still typing: don't press a button by accident
            if self.after_message and c and c in "\n ":
                self._go_on()
                return True
            return False
        if not c:
            return False
        self.type(c, ctl.get_current_event_time())
        return True

    def type(self, c, now):
        run = self.run
        if not run:
            return
        if run.key(c, now) == "bad":
            self.app.speaker.play("miss")
        self.box.refresh()
        self._guide()
        if run.done:
            self.run = None
            self.finished(run)

    def _guide(self):
        if self.run and self.keyboard.get_visible():
            c = self.run.expected
            self.keyboard.show_key("+" if self.pad and c == "\n" else c)

    def _go_on(self):
        go, self.after_message = self.after_message, None
        if go:
            go()

    # -- views ----------------------------------------------------------------
    def show_run(self, lines, finished, note="", keyboard=False, record=True, columns=None):
        self.finished = finished
        self.run = Run(lines, self.course if record else None, self.pad)
        self.note.set_text(note)
        self.note.set_visible(bool(note))
        self.keyboard.set_visible(keyboard or self.course.show_keyboard)
        self.keyboard.set_new(keyboard)
        self.box.set_run(self.run, columns)
        self.stack.set_visible_child(self.typing_view)
        self._guide()
        self.grab_focus()

    def _new_message(self, heading):
        while child := self.message.get_first_child():
            self.message.remove(child)
        self.message.append(Gtk.Label(label=heading, wrap=True, justify=Gtk.Justification.CENTER,
                                      css_classes=["title-1"]))
        self.quiet_until = GLib.get_monotonic_time() + 700_000

    def show_message(self, heading, paragraphs, go, key=""):
        self._new_message(heading)
        chart = KeyboardChart(self.pad)
        chart.show_key(key)
        self.message.append(chart)
        for p in paragraphs:
            self.message.append(Gtk.Label(label=p, wrap=True, xalign=0))
        b = Gtk.Button(label="Continue", halign=Gtk.Align.CENTER, css_classes=["pill", "suggested-action"])
        b.connect("clicked", lambda _b: self._go_on())
        self.message.append(b)
        self.after_message = go
        self.stack.set_visible_child(self.message_view)
        self.grab_focus()

    def show_summary(self, heading, rows, buttons):
        self._new_message(heading)
        self.after_message = None
        lst = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        for name, value in rows:
            row = Adw.ActionRow(title=name)
            row.add_suffix(Gtk.Label(label=value, css_classes=["numeric", "title-4"]))
            lst.append(row)
        self.message.append(lst)
        bar = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        for i, (label, action) in enumerate(buttons):
            b = Gtk.Button(label=label, css_classes=["pill"] + ["suggested-action"] * (i == 0))
            b.connect("clicked", lambda _b, f=action: f())
            bar.append(b)
        self.message.append(bar)
        self.stack.set_visible_child(self.message_view)
        bar.get_first_child().grab_focus()
        self.course.save()
        self.app.refresh()

    def show_result(self, run):
        self.result.set_text(f"{run.wpm} WPM     {run.accuracy}% right")

    def show_watch(self, keys):
        self.watch.set_markup("Look out for  <b>" + GLib.markup_escape_text(key_names(keys)) + "</b>")

    def close(self):
        self.app.nav.pop()


def together(runs):
    """Speed and accuracy over several runs."""
    good, bad = sum(r.good for r in runs), sum(r.bad for r in runs)
    keys = good + bad - sum(len(r.lines) for r in runs)
    return wpm(keys, sum(r.ms for r in runs)), percent(good, bad)


class LessonPage(TypingPage):
    """A few drills, each of whole sentences, with new keys introduced on the way."""

    def __init__(self, app, name="Lesson"):
        super().__init__(app, name)
        self.start()

    def start(self):
        self.drill, self.runs = 0, []
        if self.course.met == FIRST and not self.course.keys:
            self.show_message("Four Keys to Begin", FIRST_KEYS, self.next_drill, "f")
        else:
            self.next_drill()

    def next_drill(self):
        c = self.course
        self.drill += 1
        new = c.advance()
        if new == "shift":
            self.show_message("Capital Letters", CAPITALS, self.sentences, "D")
        elif new and new in HOME_ROW:
            c.taught()
            c.prepare()
            self.show_message(f"New home key: {key_name(new)}", [
                f"Use your {finger_of(new)} to strike the ‘{key_name(new)}’ key. Remember to "
                "position your fingers over the home keys and reach from there to all other parts "
                "of the keyboard."], lambda: self.sentences(new), new)
        elif new:
            self.meet(new, lambda: (c.taught(), c.prepare(), self.sentences(new)))
        else:
            self.sentences()

    def meet(self, key, then, times=3):
        """Alternating home+key drills (e.g. 'kiki ikki ...') three times, matching typing-tutor-4."""
        w = self.course.writer
        home = home_of(key)
        partner = home if home != key else {"f": "d", "j": "f"}.get(home, "f" if home in "asd" else "j")
        if home != key:
            note = f"Use your {finger_of(home)} to strike both the ‘{key_name(home)}’ and ‘{key_name(key)}’ keys."
        else:
            note = f"Use your {finger_of(key)} to strike the ‘{key_name(key)}’ key."
        self.heading.set_subtitle(f"New key: {key_name(key)}")
        self.show_watch([key])

        def again(n):
            if n == 0:
                then()
            else:
                self.show_run([w.key_drill(key, partner, 5)],
                              lambda r: (self.show_result(r), again(n - 1)),
                              note, keyboard=True, record=False)

        again(times)

    def sentences(self, key=""):
        c = self.course
        c.prepare()
        if len(c.known()) <= len(HOME_ROW):
            text = c.writer.plain(26, key)
            lines = wrap(text, 26)[:1]
            cols = 27
        else:
            text = c.writer.passage(c.length)
            if key and key not in text.lower():
                text = " ".join(filter(None, (c.writer.sentence(key) or c.writer.plain(20, key), text)))
            lines = wrap(text, WIDTH)
            cols = WIDTH + 1
        self.heading.set_subtitle(f"Drill {self.drill} of {c.drills}")
        self.show_watch(c.ranked(" ".join(lines))[:3])
        self.show_run(lines, self.drill_done, columns=cols)

    def drill_done(self, run):
        self.show_result(run)
        self.runs.append(run)
        self.course.prepare()
        if self.drill < self.course.drills:
            self.next_drill()
            return
        c, (speed, right) = self.course, together(self.runs)
        ranked = c.ranked(c.known())
        self.heading.set_subtitle("")
        self.show_summary("Lesson Finished", [
            ("Speed", f"{speed} WPM"), ("Accuracy", f"{right}%"),
            (f"Keys at your {c.goal} WPM goal", f"{c.at_goal()} of {len(c.known())}"),
            ("Going well", key_names(ranked[::-1][:3])), ("Worth more practice", key_names(ranked[:3]))],
            [("Another Lesson", self.start), ("Take a Test", self.to_test), ("Finish", self.close)])

    def to_test(self):
        self.app.nav.pop()
        self.app.open_test("My keys")


class OneKeyPage(LessonPage):
    """Practice for a single key of your choice."""

    def __init__(self, app, key):
        self.only = key
        super().__init__(app, "One Key")

    def start(self):
        self.meet(self.only, lambda: self.show_summary(
            f"That Was {key_name(self.only)}", [("Speed and accuracy", self.result.get_text())],
            [("Again", self.start), ("Finish", self.close)]))


class ExercisePage(TypingPage):
    """One exercise of a course after another."""

    def __init__(self, app, info, lesson, step):
        self.pad = info.pad
        if self.pad:
            self.hint = KeypadPage.hint
        super().__init__(app, info.title)
        self.info = info
        self.open(lesson, step)

    def open(self, lesson, step):
        self.lesson, self.step, self.runs = lesson, step, []
        self.app.place = ("lesson", lesson)        # where leaving leads
        self.course.started = True
        self.result.set_text("")
        number = self.info.lessons.index(lesson) + 1
        self.heading.set_subtitle(f"Lesson {number}: {lesson_title(self.info, lesson)} · {courses.STEPS[step]}"
                                  + (f", {lesson.steps.index(step) + 1} of {len(lesson.steps)}" if len(lesson.steps) > 1 else ""))
        if step == "keys" and lesson.capitals:
            self.show_message("Capital Letters", CAPITALS, self.new_keys, "D")
        elif step == "keys" and lesson is courses.TOUCH.lessons[0]:
            self.show_message("The Home Row", HOME_KEYS, self.new_keys, "f")
        elif step == "keys" and self.pad and number == 1:
            self.show_message("The Number Pad", KEYPAD, self.new_keys, "5")
        elif step == "keys":
            self.new_keys()
        elif step == "story":
            text = simpler(list(stories().values())[number - 1], self.course)
            self.watch.set_visible(False)
            self.show_run(wrap(text, courses.LONG_WIDTH), self.finish, columns=courses.LONG_WIDTH + 1)
        else:
            lines, columns = courses.write(self.course, self.info, lesson, step)
            self.show_watch(courses.weakest(self.course, self.info, lesson, "".join(lines)))
            self.show_run(lines, self.finish, columns=columns)

    def new_keys(self, at=0):
        """Each new key by turns with the home key of its finger."""
        keys = self.lesson.keys
        if at == len(keys):
            self.finish(None)
            return
        key, c = keys[at], self.course
        if self.pad:
            line, home = c.pad_drill(key)
            note = f"{key} goes with {home}"
        else:
            home = home_of(key)
            if home == key:                        # a home key takes turns with the one beside it
                home = {"a": "s", "s": "d", "d": "f", "f": "d", "j": "k", "k": "j", "l": "k", ";": "l"}[key]
            line = c.writer.key_drill(key, home)
            note = f"Use your {finger_of(key)} to strike the ‘{key_name(key)}’ key."
        self.show_watch([key])
        self.show_run([line] * (1 if len(keys) > 4 else 2),
                      lambda run: (self.show_result(run), self.runs.append(run), self.new_keys(at + 1)),
                      note, keyboard=True, record=False)

    def finish(self, run):
        if run:
            self.runs.append(run)
        c, info, lesson, step = self.course, self.info, self.lesson, self.step
        before = courses.lesson_done(c, info, lesson)
        courses.finish(c, info, lesson, step)
        speed, right = together(self.runs)
        rows = [("Speed", f"{speed} WPM"), ("Accuracy", f"{right}%")]
        weak = courses.weakest(c, info, lesson, "".join(run.lines)) if run and step != "story" else ""
        if weak:
            rows.append(("Worth more practice", key_names(weak)))
        heading = f"{courses.STEPS[step]}: Finished"
        if not before and courses.lesson_done(c, info, lesson):
            heading = f"Lesson {info.lessons.index(lesson) + 1} Finished"
            if not courses.next_exercise(c, info):
                heading = f"{info.title}: Course Finished"
        after = courses.following(info, lesson, step)
        buttons = [("Again", lambda: self.open(lesson, step)), ("Back to Lesson", self.close)]
        if after:
            label = f"Next: {courses.STEPS[after[1]]}" if after[0] is lesson else "Next Lesson"
            # after many slips, trying again is the first thing offered
            buttons.insert(0 if right >= 80 else 1, (label, lambda: self.open(*after)))
        self.show_summary(heading, rows, buttons)


def lesson_title(info, lesson):
    return lesson.title or list(stories())[info.lessons.index(lesson)]


class KeypadPage(TypingPage):
    pad = True
    hint = "Press + or Enter at the end of a line, and Escape to leave."

    def __init__(self, app, test=False):
        super().__init__(app, "Keypad Test" if test else "Keypad Lesson")
        self.test = test
        self.show_message("The Number Pad", KEYPAD, self.start, "5")

    def start(self):
        self.drill, self.runs = 0, []
        self.next_drill()

    def next_drill(self):
        self.drill += 1
        new = "" if self.test else self.course.advance_pad()
        if not new:
            self.lines()
            return
        line, home = self.course.pad_drill(new)
        self.heading.set_subtitle(f"New key: {new}")
        self.show_watch([new])
        self.show_run([line, line], lambda r: (self.show_result(r), self.lines()),
                      f"{new} is a short reach from {home}", keyboard=True, record=False)

    def lines(self):
        lines = [self.course.pad_line() for _ in range(6 if self.test else 3)]
        self.heading.set_subtitle("" if self.test else f"Drill {self.drill} of {self.course.drills}")
        self.show_watch(self.course.ranked("".join(lines), True)[:3])
        self.show_run(lines, self.drill_done, columns=31)

    def drill_done(self, run):
        c = self.course
        self.show_result(run)
        self.runs.append(run)
        if self.test:
            c.add_test("Keypad", run)
        elif self.drill < c.drills:
            self.next_drill()
            return
        speed, right = together(self.runs)
        ranked = c.ranked(c.known(True), True)
        self.heading.set_subtitle("")
        self.show_summary("Keypad Finished", [
            ("Speed", f"{speed} WPM"), ("Accuracy", f"{right}%"),
            ("Keys met", f"{c.pad_level} of {len(PAD_KEYS)}"), ("Worth more practice", key_names(ranked[:3]))],
            [("Again", self.start), ("Finish", self.close)])


class TestPage(TypingPage):
    """A longer text whose result is kept."""
    CHOSEN = "All my chosen keys"
    WHOLE = "Every symbol"

    def __init__(self, app, name, text=None):
        super().__init__(app, name)
        self.name, self.text = name, text
        self.watch.set_visible(False)
        self.start()

    def start(self):
        c, text = self.course, self.text
        if not text:
            w = c.writer
            if self.name == self.CHOSEN:
                w.learn(c.wanted(), True)
                w.focus = ""
                text = " ".join([w.passage(340), w.sentence(c.rng.choice(DIGITS if c.numbers else MARKS))])
            elif self.name == self.WHOLE:
                w.learn(KEYS, True)
                w.focus, w.gentle = "", False
                # some of everything, whatever the student's weak spots
                parts = [w.sentence(c.rng.choice(group)) for group in (MARKS, *GROUPS.values())]
                text = " ".join([w.passage(200), *parts])
            else:
                text = w.passage(420)
            c.prepare()
        text = " ".join(text.split()) if not c.double_space else text
        self.result.set_text("")
        self.show_run(wrap(text, 64, 14), self.done, columns=65)

    def done(self, run):
        self.course.add_test(self.name, run)
        rows = [("Speed", f"{run.wpm} WPM"), ("Accuracy", f"{run.accuracy}%")]
        rows += [(name, f"{run.kinds.wpm(k)} WPM") for k, name in
                 (("letter", "Letters"), ("number", "Figures"), ("symbol", "Symbols")) if run.kinds.wpm(k)]
        self.show_summary("Test Finished", rows, [("Again", self.start), ("Finish", self.close)])


class PlacementPage(TestPage):
    def __init__(self, app):
        super().__init__(app, "Starting point", (HERE / "placement.txt").read_text("utf-8"))

    def done(self, run):
        c = self.course
        c.add_test(self.name, run)
        stage = c.place(run)
        c.started = True
        # those who know the letters can go on to speed
        c.course_id = "touch" if courses.next_exercise(c, courses.TOUCH) else "speed"
        self.show_summary("Your Starting Point", [
            ("Speed", f"{run.wpm} WPM"), ("Accuracy", f"{run.accuracy}%"),
            ("A goal to aim for", f"{c.goal} WPM"), ("You start with", stage),
            ("Your course", courses.COURSES[c.course_id].title)],
            [("First Lesson", self.lesson), ("Finish", self.close)])

    def lesson(self):
        self.app.nav.pop()
        self.app.open_next()
