"""The courses to choose from: their lessons and exercises, what a student has finished, and the text to type."""
from dataclasses import dataclass

from .course import DIGITS, GROUPS, HOME_ROW, LETTERS, MARKS, PAD_KEYS
from .writer import wrap

WIDTH, LONG_WIDTH = 44, 64         # characters in a line
PLAIN = LETTERS + MARKS
STEPS = {"keys": "New keys", "drill": "Key drill", "words": "Words", "text": "A short text", "long": "A longer text",
         "figures": "Figures", "more": "More figures", "story": "The story"}


@dataclass(frozen=True)
class Lesson:
    id: str
    title: str
    keys: str = ""                 # what it is about
    scope: str = PLAIN             # every key its text may use
    steps: tuple = ("keys", "drill", "words", "text")
    shift: bool = True             # are there capitals?
    capitals: bool = False         # is it about capitals?


@dataclass(frozen=True)
class CourseInfo:
    id: str
    title: str
    about: str
    lessons: tuple
    pad: bool = False


def _touch():
    lessons, scope = [], ""
    for keys, title in ((HOME_ROW, "The home row"), ("en", "E and N"), ("it", "I and T"), ("or", "O and R"),
                        ("hu", "H and U"), (".", "Capitals and full stop"), ("cm", "C and M"), ("gy", "G and Y"),
                        ("pb", "P and B"), ("wv", "W and V"), (",x", "X and comma"), ("qz", "Q and Z"),
                        (MARKS, "Apostrophe, question mark and hyphen")):
        scope += keys
        lessons.append(Lesson(keys, title, keys, scope, shift="." in scope, capitals=keys == "."))
    return tuple(lessons)


def _in_turn(base, *parts):
    """Lessons that each add some keys to those before."""
    lessons = []
    for keys, title in parts:
        base += keys
        lessons.append(Lesson(keys, title, keys, base, ("keys", "drill", "text")))
    return lessons


def _speed():
    steps = ("drill", "words", "text", "long")
    return (Lesson("home", "The home row", "asdfghjkl;", steps=steps),
            Lesson("index", "Index fingers", "rtfgvbyuhjnm", steps=steps),
            Lesson("middle", "Middle fingers", "edcik,", steps=steps),
            Lesson("ring", "Ring fingers", "wsxol.", steps=steps),
            Lesson("little", "Little fingers", "qazp;'?-", steps=steps),
            Lesson("common", "Everyday words", steps=("words", "text", "long")))


def _marks():
    p = GROUPS["programming"]
    return tuple(_in_turn(PLAIN + DIGITS, (GROUPS["colons"], "Exclamation mark, colon and brackets"),
                          (GROUPS["double_quotes"], "Double quotes"), (GROUPS["money"], "Money, email and office"),
                          (p[:5], "Sums, hash and underscore"), (p[5:11], "Angle, square and curly brackets"),
                          (p[11:], "Caret, tilde, backtick, bar and backslash")))


def _pad():
    lessons, scope = [], ""
    for n, title in ((3, "4, 5 and 6"), (5, "8 and 2"), (7, "9 and 1"), (9, "7 and 3"), (11, "0 and the point")):
        keys, scope = PAD_KEYS[len(scope):n], PAD_KEYS[:n]
        lessons.append(Lesson(keys, title, keys, scope, ("keys", "figures", "more")))
    return tuple(lessons)


TOUCH = CourseInfo("touch", "Touch Typing", "Learn where every letter and the common marks are, a few keys at a time, "
                   "until you can type with all your fingers and without looking down.", _touch())
SPEED = CourseInfo("speed", "Speed Building", "For when you know the letters and want to be quicker and surer. Work on "
                   "one pair of fingers at a time, then on everyday words and longer texts.", _speed())
EXTRAS = (
    CourseInfo("numbers", "Numbers", "The figures along the top of the keyboard, two fingers at a time. "
               "It helps to know the letters first.",
               (*_in_turn(PLAIN, ("4567", "4, 5, 6 and 7"), ("38", "3 and 8"), ("29", "2 and 9"), ("10", "1 and 0")),
                Lesson("all", "All the figures", DIGITS, PLAIN + DIGITS, ("drill", "text", "long")))),
    CourseInfo("marks", "Special Marks", "Brackets, quotes, money signs and the symbols used in programming. "
               "It helps to know the letters and figures first.", _marks()),
    CourseInfo("keypad", "Number Pad", "Quick figures with your right hand, for keyboards with a number pad.", _pad(), True),
    CourseInfo("stories", "Stories", "Five short stories to type from beginning to end.",
               tuple(Lesson(f"story{n}", "", steps=("story",)) for n in range(5))),
)
PACE = CourseInfo("pace", "At Your Own Pace", "Lessons without a timetable. A new key arrives when you are ready for it, "
                  "and the keys you find hard turn up more often.", ())
COURSES = {c.id: c for c in (TOUCH, SPEED, *EXTRAS, PACE)}


# -- what has been finished ---------------------------------------------------
def step_id(lesson, step):
    return f"{lesson.id} {step}"


def step_done(student, info, lesson, step):
    return step_id(lesson, step) in student.finished.get(info.id, ())


def lesson_done(student, info, lesson):
    """Every exercise finished or, for touch typing, the keys learned some other way."""
    if all(step_done(student, info, lesson, s) for s in lesson.steps):
        return True
    return info is TOUCH and set(lesson.keys) <= set(student.met) - {student.new_key} \
        and (student.shift or not lesson.capitals)


def progress(student, info):
    """(lessons finished, lessons in all)"""
    return sum(lesson_done(student, info, x) for x in info.lessons), len(info.lessons)


def begun(student, info):
    return bool(student.finished.get(info.id)) or progress(student, info)[0] > 0


def next_exercise(student, info):
    """(lesson, step) for the first exercise still to do, or None."""
    for x in info.lessons:
        if not lesson_done(student, info, x):
            return x, next(s for s in x.steps if not step_done(student, info, x, s))
    return None


def following(info, lesson, step):
    """The exercise after this one, or None at the end of the course."""
    every = [(x, s) for x in info.lessons for s in x.steps]
    at = every.index((lesson, step)) + 1
    return every[at] if at < len(every) else None


def finish(student, info, lesson, step):
    """Note that an exercise is finished. A finished lesson's keys count as met everywhere in the app."""
    found = student.finished.setdefault(info.id, [])
    if step_id(lesson, step) not in found:
        found.append(step_id(lesson, step))
    if not all(step_done(student, info, lesson, s) for s in lesson.steps):
        return
    if info is TOUCH:
        student.met += "".join(k for k in lesson.keys if k not in student.met)
        student.shift = student.shift or lesson.capitals
        if student.new_key and student.new_key in lesson.keys:
            student.new_key = ""
        student.prepare()
    elif info.pad:
        student.pad_level = max(student.pad_level, len(lesson.scope))


def weakest(student, info, lesson, among):
    """Up to three of the keys in `among` that need most practice: the lesson's own, met or not, if it has any."""
    if not lesson.keys:
        return "".join(student.ranked(among, info.pad)[:3])
    keys = [k for k in lesson.keys if k in among.lower()]
    return "".join(sorted(keys, key=lambda k: -student.key(k, info.pad).need(student.goal))[:3])


# -- what to type -------------------------------------------------------------
def write(student, info, lesson, step):
    """(lines, characters in a full line) for any exercise but "keys" and "story"."""
    if info.pad:
        return [student.pad_line(known=lesson.scope) for _ in range(3 if step == "figures" else 6)], 31
    w, width = student.writer, LONG_WIDTH if step == "long" else WIDTH
    w.learn(lesson.scope, lesson.shift)
    w.gentle, w.focus = not set(lesson.keys) & set(GROUPS["programming"]), ""
    w.need = {k: 1 if k in lesson.keys else student.key(k).need(student.goal) / 2 for k in lesson.scope}
    try:
        text = {"drill": _drill, "words": _words, "text": _text, "long": _text}[step](w, lesson, step)
    finally:
        student.prepare()
    return wrap(text, width), width + 1


def _drill(w, lesson, _step):
    """Small groups of the lesson's keys, each key as often as the others."""
    few = len(lesson.keys) < 4
    out, bag = [], []
    while sum(map(len, out)) + len(out) < 2 * WIDTH - 5:
        group = ""
        for _ in range(w.rng.randint(3, 4)):
            if not bag:
                bag = list(lesson.keys * (3 if few else 1) + (HOME_ROW if few else ""))
                w.rng.shuffle(bag)
            c = bag.pop()
            group += c.upper() if lesson.capitals and w.rng.random() < .4 else c
        out.append(group)
    return " ".join(out)


def _words(w, lesson, _step):
    keys, out = lesson.keys or " ", []
    for k in keys:
        plain = k if k.isalpha() or k == ";" else ""
        for _ in range(40):                        # plain() often uses the key it is asked for, but need not
            some = w.plain(max(16, 4 * WIDTH // len(keys) - 8), plain).split()
            if plain in "".join(some):
                break
        if k in ".,?":
            some = [x.rstrip(";") + k for x in some]
        elif k == "'":
            some = [f"'{x.rstrip(';')}'" for x in some]
        elif k == "-":
            some = ["-".join(some[i:i + 2]) for i in range(0, len(some), 2)]
            if "-" not in some[0]:
                some[0] += "-" + some[0]
        out += some
    if lesson.capitals:
        out = [x.capitalize() for x in out]
    return " ".join(out)


def _text(w, lesson, step):
    keys = list(lesson.keys)
    if len(keys) > 7:
        keys = w.rng.sample(keys, 4)
    w.rng.shuffle(keys)
    length, gap = (400 if step == "long" else 4 * WIDTH), "  " if w.double_space else " "
    out = ""
    for k in keys:
        if k not in out.lower():
            s = w.sentence(k) or (w.plain(20, k) if k.isalpha() or k == ";" else
                                  " ".join(k + x for x in w.plain(16).split()))
            out += (gap if out[-1:] in tuple(".!?") else " ") * bool(out) + s
    if length - len(out) > 25:
        out += (gap if out[-1:] in tuple(".!?") else " ") * bool(out) + w.passage(length - len(out))
    return out
