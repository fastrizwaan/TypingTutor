"""One student's course: which keys are known, how well, what comes next, and saving it all."""
import datetime
import json
import os
import random
import re
from pathlib import Path

from .writer import Writer

FOLDER = "TypingTutor"                # where progress is kept, under the user's data directory
HOME_ROW = "asdfjkl;"
LETTERS = HOME_ROW + "enitorhu.cmgypbwv,xqz"
MARKS = "'?-"                       # with . , and ; these are all that ordinary sentences need
DIGITS = "1234567890"
# Groups of keys that each student can switch on or off: attribute -> keys. They are taught in this order.
GROUPS = {"numbers": DIGITS, "colons": "!:()", "double_quotes": '"', "money": "$%&/@",
          "programming": "+=*#_<>[]{}^~`|\\"}
KEYS = LETTERS + MARKS + "".join(GROUPS.values())
FIRST = HOME_ROW[:4]                  # keys known at the very start
SHIFT_AFTER = "."                     # capitals begin once sentences can end properly
STAGES = [("The first four keys", FIRST), ("Home row", HOME_ROW), ("All letters", LETTERS),
          ("Letters and punctuation", LETTERS + MARKS), ("All the keys I have chosen", KEYS)]
OLD_ORDER = "fjdksla;" + LETTERS[8:] + "'?!-\":()" + DIGITS + "$%&/@" + GROUPS["programming"]      # for progress saved by 0.1
PAD_KEYS = "546829173" + "0."
PAD_FIRST = 3
LONGEST_PAUSE = 3000                  # ms; more than this is a rest, not slow typing


def wpm(keys, ms):
    """Words a minute, counting five keys as a word."""
    return round(keys * 12000 / ms) if ms > 0 else 0


def percent(good, bad):
    return round(100 * good / (good + bad)) if good + bad else 0


def kind_of(c):
    return "number" if c.isdigit() else "letter" if c.lower() in LETTERS + MARKS + ":()\"" else "symbol"


# -- students -----------------------------------------------------------------
def folder():
    base = os.environ.get("TYPINGTUTOR_DATA") or os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    return Path(base) / FOLDER


def students():
    """Everybody on this computer, whoever was here last coming first."""
    found = []
    for path in folder().glob("student-*.json"):
        if not re.fullmatch(r"student-\d+\.json", path.name):
            continue
        try:
            d = json.loads(path.read_text("utf-8"))
            found.append({"path": path, "name": d["name"], "level": d["level"], "scores": d["scores"],
                          "when": path.stat().st_mtime})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(found, key=lambda s: -s["when"])


def new_student_path():
    n = 1
    while (path := folder() / f"student-{n}.json").exists():
        n += 1
    return path


def tidy_name(name, own=None):
    """The name neatly spaced, or None if another student already uses it."""
    name = " ".join(name.split())[:40]
    others = {s["name"].casefold() for s in students() if s["path"] != own}
    return None if name and name.casefold() in others else name


# -- measuring ----------------------------------------------------------------
class Key:
    """How one key is going. Recent typing counts most: every press moves the averages a little.
    Slips are rarer, so they are averaged over longer; one alone should not undo good work."""
    BLEND, SLIP_BLEND = .12, .05

    def __init__(self, ms=0.0, slips=0.0, presses=0):
        self.ms, self.slips, self.presses = ms, slips, presses

    def press(self, good, ms):
        self.presses += 1
        self.ms += (ms - self.ms) * max(self.BLEND, 1 / self.presses)
        self.slips += ((not good) - self.slips) * max(self.SLIP_BLEND, 1 / self.presses)

    def settled(self, goal):
        """Comfortable enough to move on: accurate, and half way to the goal, or simply well practised."""
        if self.presses < 12 or self.slips > .12:
            return False
        return wpm(1, self.ms) >= goal / 2 or self.presses >= 40

    def need(self, goal):
        """0 for a key at the goal speed with no slips, up to 1 for a new or troublesome one."""
        if not self.presses:
            return 1.0
        slow = min(1, max(0, self.ms * goal / 12000 - 1) / 2)       # 1 at a third of the goal speed
        return min(1.0, max(slow, min(1, self.slips * 3)) + (.4 if self.presses < 12 else 0))


class Tally:
    """[right, wrong, ms] for each key, for the report."""

    def __init__(self, rows=None):
        self.rows = rows or {}

    def add(self, key, good, ms):
        r = self.rows.setdefault(key, [0, 0, 0])
        r[0 if good else 1] += 1
        r[2] += ms

    def merge(self, other):
        for key, r in other.rows.items():
            self.rows[key] = [a + b for a, b in zip(self.rows.get(key, [0, 0, 0]), r)]

    def wpm(self, key):
        r = self.rows.get(key)
        return wpm(r[0] + r[1], r[2]) if r else None

    def accuracy(self, key):
        r = self.rows.get(key)
        return percent(r[0], r[1]) if r else None

    def total(self):
        return [sum(col) for col in zip(*self.rows.values())] or [0, 0, 0]


HANDS = "new", "always", "never"                   # when to show hands: with new keys, and so on


class Course:
    SAVED = ("name", "started", "goal", "drills", "length", "sound", "show_keyboard", "double_space", "phrases", "theme",
             "flush", "sidebar_left", "deep", "swap_light", "swap_dark", "hands", "moving", *GROUPS, "met", "shift", "new_key", "pad_level", "tests", "scores", "start_round", "course_id", "finished")

    def __init__(self, path=None, rng=None):
        self.path = Path(path) if path else new_student_path()
        self.rng = rng or random.Random()
        self.writer = Writer(rng=self.rng, more_words=[folder() / "words"])
        self.name = ""
        self.reset()
        self.load()

    def reset(self):
        self.theme = getattr(self, "theme", "system")     # a matter of taste, not progress
        self.flush = getattr(self, "flush", False)          # the page reaches the window's edges
        self.sidebar_left = getattr(self, "sidebar_left", False)
        self.deep = getattr(self, "deep", False)            # lessons on the sidebar's colour
        self.swap_light = getattr(self, "swap_light", False)    # the lesson keyboard's two colours change places,
        self.swap_dark = getattr(self, "swap_dark", False)      # in light themes and in dark ones
        self.hands = getattr(self, "hands", "new")          # on the lesson keyboard: one of HANDS
        self.moving = getattr(self, "moving", True)         # and they show how to reach each key
        self.started = False
        self.goal, self.drills, self.length = 25, 8, 90
        self.sound, self.show_keyboard, self.double_space = True, False, False
        self.numbers = True                        # one attribute for each of GROUPS
        self.colons = self.double_quotes = self.money = self.programming = False
        self.phrases = False                       # may moths bring two words at once?
        self.met, self.shift = FIRST, False        # keys in the order they were learned
        self.new_key = ""                          # introduced but not taught yet
        self.pad_level = PAD_FIRST
        self.keys, self.pad = {}, {}
        self.session, self.history = Tally(), Tally()
        self.pad_session, self.pad_history = Tally(), Tally()
        self.tests, self.scores = [], []
        self.start_round = 1                       # of Letter Invasion
        self.course_id, self.finished = "", {}      # the course chosen from courses.py, and exercises done in each
        self.prepare()

    # -- storage --------------------------------------------------------------
    def load(self):
        try:
            d = json.loads(self.path.read_text("utf-8"))
        except FileNotFoundError:
            return
        except (OSError, ValueError):
            self._set_aside()
            return
        try:
            for k in self.SAVED:
                setattr(self, k, d.get(k, getattr(self, k)))
            if self.hands not in HANDS:
                self.hands = HANDS[0]
            if "met" not in d:
                self.met = OLD_ORDER[:d["level"]]
                self.programming = d.get("every_symbol", False)
            self.keys = {c: Key(*v) for c, v in d["keys"].items()}
            self.pad = {c: Key(*v) for c, v in d["pad"].items()}
            self.history, self.pad_history = Tally(d["history"]), Tally(d["pad_history"])
        except (KeyError, TypeError, AttributeError):
            self._set_aside()
            self.reset()
        self.prepare()

    def _set_aside(self):
        """Keep a damaged file for rescue instead of writing over it."""
        try:
            self.path.rename(self.path.with_suffix(".damaged"))
        except OSError:
            pass

    def save(self):
        history, pad_history = Tally(dict(self.history.rows)), Tally(dict(self.pad_history.rows))
        history.merge(self.session)
        pad_history.merge(self.pad_session)
        d = {k: getattr(self, k) for k in self.SAVED}
        d.update(level=len(self.known()), keys={c: [k.ms, k.slips, k.presses] for c, k in self.keys.items()},
                 pad={c: [k.ms, k.slips, k.presses] for c, k in self.pad.items()},
                 history=history.rows, pad_history=pad_history.rows)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d), "utf-8")
        tmp.replace(self.path)

    # -- the course -----------------------------------------------------------
    def wanted(self):
        """The keys this student has chosen to learn, in teaching order."""
        off = {c for group, keys in GROUPS.items() if not getattr(self, group) for c in keys}
        return "".join(c for c in KEYS if c not in off)

    def known(self, pad=False):
        """Keys learned so far, the latest last. Switching a group off hides its keys but forgets nothing."""
        if pad:
            return PAD_KEYS[:self.pad_level]
        wanted = self.wanted()
        return "".join(c for c in self.met if c in wanted)

    def to_come(self):
        return "".join(c for c in self.wanted() if c not in self.met)

    def prepare(self):
        """Tell the writer what it may use and what needs practice."""
        w = self.writer
        w.gentle = not self.programming
        if self.new_key not in self.known():       # its group was switched off before it was taught
            self.met = self.met.replace(self.new_key, "")
            self.new_key = ""
        if w.known != set(self.known()) or w.shift != self.shift:
            w.learn(self.known(), self.shift)
        w.double_space = self.double_space
        w.need = {c: self.key(c).need(self.goal) for c in self.known()}
        # every drill works on something that stands in the way of the next key, the newest first
        unsettled = [c for c in self.known() if not self.key(c).settled(self.goal)]
        if not self.to_come() and w.gentle:
            unsettled = [c for c in unsettled if c.isalpha()]       # nothing to unlock, so no drilling of marks
        w.focus = self.known()[-1] if self.known()[-1] in unsettled else self.rng.choice(unsettled or [""])

    def key(self, c, pad=False):
        return (self.pad if pad else self.keys).get(c) or Key()

    def state(self, c):
        """How a key stands: "settled", "practising", "to come", or "" if it is not wanted."""
        if c not in self.wanted():
            return ""
        return "to come" if c not in self.met else "settled" if self.key(c).settled(self.goal) else "practising"

    def next_step(self):
        """What the next lesson is for, without starting it: (what, keys)."""
        if self.new_key:
            return "new", self.new_key
        if not self.shift and SHIFT_AFTER in self.met and self.ready():
            return "shift", ""
        if self.to_come() and self.ready():
            return "new", self.to_come()[0]
        known = self.known()
        weak = [c for c in self.ranked(known) if self.state(c) == "practising"]
        weak.sort(key=lambda c: c != known[-1])                     # the newest comes first
        return ("practise", "".join(weak[:3])) if weak else ("done", "")

    def stages(self):
        """(name, keys met, keys in all) for each stage of the course that adds something."""
        found, wanted = [], self.wanted()
        for name, keys in STAGES:
            keys = [c for c in keys if c in wanted]
            if not found or len(keys) > found[-1][2]:
                found.append((name, sum(c in self.met for c in keys), len(keys)))
        return found

    def ready(self, pad=False):
        """Time for a new key? The newest must be settled, and four in five of the others."""
        known = self.known(pad)
        unsettled = [c for c in known if not self.key(c, pad).settled(self.goal)]
        return known[-1] not in unsettled and len(unsettled) <= len(known) / 5

    def advance(self):
        """Move on if ready. Returns "", "shift" or the key to introduce."""
        if self.new_key:
            return self.new_key
        if not self.shift and SHIFT_AFTER in self.met and self.ready():
            self.shift = True
            self.prepare()
            return "shift"
        if self.to_come() and self.ready():
            self.new_key = self.to_come()[0]
            self.met += self.new_key
            self.prepare()
        return self.new_key

    def advance_pad(self):
        if self.pad_level < len(PAD_KEYS) and self.ready(True):
            self.pad_level += 1
            return PAD_KEYS[self.pad_level - 1]
        return ""

    def taught(self):
        self.new_key = ""

    def go_to(self, keys):
        """Go straight to a point in the course where `keys` are known."""
        self.met, self.new_key = "".join(c for c in keys if c in self.wanted()), ""
        self.shift = len(self.met) > KEYS.index(SHIFT_AFTER) + 1
        self.prepare()

    def place(self, run):
        """Choose a starting point from the placement text."""
        self.goal = max(20, min(150, 5 * round(run.wpm * 1.25 / 5)))
        ok = lambda kind, least: run.kinds.wpm(kind) is not None and \
            run.kinds.wpm(kind) >= least and run.kinds.accuracy(kind) >= 85
        name, keys = STAGES[0 if not ok("letter", 18) else 4 if ok("number", 14) or not self.numbers else 3]
        self.go_to(keys)
        return name

    # -- typing ---------------------------------------------------------------
    def record(self, char, good, ms, pad=False):
        c = char.lower()
        if c not in (PAD_KEYS if pad else KEYS):
            return
        (self.pad if pad else self.keys).setdefault(c, Key()).press(good, ms)
        (self.pad_session if pad else self.session).add(c, good, ms)

    def ranked(self, chars, pad=False):
        """The keys in `chars`, those that need most practice first."""
        found = {c for c in chars.lower() if c in self.known(pad)}
        return sorted(found, key=lambda c: (-self.key(c, pad).need(self.goal), c))

    def at_goal(self, pad=False):
        return sum(1 for c in self.known(pad)
                   if self.key(c, pad).presses and wpm(1, self.key(c, pad).ms) >= self.goal)

    def add_test(self, name, run):
        self.tests.append({"date": datetime.date.today().isoformat(), "kind": name, "wpm": run.wpm,
                           "accuracy": run.accuracy,
                           **{k: run.kinds.wpm(k) or 0 for k in ("letter", "number", "symbol")}})

    # -- the keypad -----------------------------------------------------------
    def pad_entry(self, known=""):
        """Something you might really type on a keypad: a quantity, a price, a telephone number."""
        known = known or self.known(True)
        digits = [c for c in known if c != "."]
        weights = [.1 + self.key(c, True).need(self.goal) for c in digits]
        pick = lambda n: "".join(self.rng.choices(digits, weights, k=n))
        kinds = ["quantity", "telephone"] + ["price"] * 2 * ("." in known)
        kind = self.rng.choice(kinds)
        if kind == "price":
            return f"{pick(self.rng.randint(1, 3))}.{pick(2)}"
        return pick(self.rng.randint(2, 4) if kind == "quantity" else 7)

    def pad_line(self, width=30, known=""):
        out = self.pad_entry(known)
        while len(more := f"{out} {self.pad_entry(known)}") <= width:
            out = more
        return out

    def pad_drill(self, key):
        home = {"0": "5", ".": "6"}.get(key) or "456"[(int(key) - 1) % 3]
        if key == home:
            home = "5" if key != "5" else "4"
        return self.writer.key_drill(key, home), home


class Run:
    """Copying some lines. It is fed one character at a time and keeps score."""

    def __init__(self, lines, course=None, pad=False):
        self.lines, self.course, self.pad = lines, course, pad
        self.row = self.col = 0
        self.errors = [set() for _ in lines]
        self.kinds = Tally()
        self.good = self.bad = self.timed = 0
        self.ms = 0.0
        self.last = None               # when the previous key came, or None at the start of a line

    @property
    def done(self):
        return self.row >= len(self.lines)

    @property
    def expected(self):
        if self.done:
            return ""
        line = self.lines[self.row]
        return line[self.col] if self.col < len(line) else "\n"

    def key(self, char, now):
        """`char` was typed at `now` (ms). Returns "good", "bad", "back" or None if ignored."""
        if self.done or (char == "\b" and not self.col):
            return None
        took = None if self.last is None else max(1, min(LONGEST_PAUSE, now - self.last))
        self.last = now
        self.ms += took or 0
        if char == "\b":
            self.col -= 1
            self.errors[self.row].discard(self.col)
            return "back"
        want = self.expected
        good = char == want or (want == "\n" and (char == " " or self.pad and char == "+"))
        if took:
            self.timed += 1
        if took and want not in " \n":
            self.kinds.add(kind_of(want), good, took)
            if self.course:
                self.course.record(want, good, took, self.pad)
        if not good:
            self.errors[self.row].add(self.col)
        self.col += 1
        if want == "\n":
            wrong = len(self.errors[self.row])
            self.bad += wrong
            self.good += self.col - wrong
            self.row, self.col, self.last = self.row + 1, 0, None
        return "good" if good else "bad"

    @property
    def wpm(self):
        """Finished keys over all the time spent, so corrections cost time but earn nothing."""
        return wpm(max(0, self.good + self.bad - self.row), self.ms)

    @property
    def accuracy(self):
        return percent(self.good, self.bad)
