"""Writes the practice sentences.

Words live in words/*.txt and sentence patterns in patterns.txt, both meant for people to read and
edit. The writer is told which keys are known and how much each one needs practice. It then picks a
key to work on, a pattern that can contain it, and words that suit.
"""
import random
import re
from pathlib import Path

HERE = Path(__file__).parent
DETERMINERS = ("the", "the", "a", "our", "my", "one", "some", "every", "another", "your")
SLOT = re.compile(r"\{\{|\}\}|\{(?:(a|the) )?([a-z]+)(?:\.([a-z.]+))?\}")
FIGURE_KEYS = {"time": ":", "price": ".", "plus": "+=", "minus": "-=", "product": "*=", "quotient": "/="}
FIGURES = ("num", "date", "big", "year", "time", "price", "percent", "plus", "minus", "product", "quotient")
# words that sound different from the way they are spelt
AN_ANYWAY = ("hour", "honest", "heir", "x-ray")
A_ANYWAY = ("uni", "ukulele", "useless", "one", "eucal", "european")


class Unfit(Exception):
    """This pattern cannot be filled with the keys known so far."""


# -- grammar ------------------------------------------------------------------
def article(word):
    w = word.lower()
    if w.startswith(AN_ANYWAY):
        return "an"
    if w.startswith("unim") or w.startswith("unin"):
        return "an"
    return "a" if w[:1] not in "aeiou" or w.startswith(A_ANYWAY) else "an"


def many(word):
    if re.search(r"(s|x|z|ch|sh)$", word):
        return word + "es"
    if re.search(r"[^aeiou]y$", word):
        return word[:-1] + "ies"
    return word + "s"


def past(verb):
    if re.search(r"[^aeiou]y$", verb):
        return verb[:-1] + "ied"
    return verb + ("d" if verb.endswith("e") else "ed")


def ing(verb):
    if verb.endswith("ie"):
        return verb[:-2] + "ying"
    if verb.endswith("e") and not verb.endswith(("ee", "oe", "ye")):
        verb = verb[:-1]
    return verb + "ing"


def on_first(change, phrase):
    """"haggle over" -> "haggled over": only the verb changes."""
    verb, *rest = phrase.split(" ")
    return " ".join([change(verb), *rest])


class Entry:
    """One word and its forms. In the files, slashes give irregular forms."""

    def __init__(self, text):
        parts = text.split("/")
        self.base = parts[0]
        self.forms = {"": parts[0], "many": parts[1] if len(parts) == 2 else None,
                      "past": parts[1] if len(parts) == 3 else None,
                      "ing": parts[2] if len(parts) == 3 else None}

    def form(self, name):
        known = self.forms.get(name)
        if known is None:
            make = {"many": many, "s": lambda w: on_first(many, w), "past": lambda w: on_first(past, w),
                    "ing": lambda w: on_first(ing, w), "code": lambda w: re.sub(r"\W", "_", w.lower())}
            known = self.forms[name] = make[name](self.base)
        return known


def load_words(*folders):
    """The word lists. Files of the same name in further folders add to them."""
    out = {}
    for path in [p for folder in (HERE / "words", *folders) for p in sorted(Path(folder).glob("*.txt"))]:
        lines = (line for line in path.read_text("utf-8").splitlines() if not line.startswith("#"))
        out.setdefault(path.stem, []).extend(
            Entry(w.strip()) for line in lines for w in line.split(",") if w.strip(" /"))
    return out


def load_patterns(path=HERE / "patterns.txt"):
    """The sentence patterns, and the names they use for word lists."""
    patterns, names = [], {}
    for line in Path(path).read_text("utf-8").splitlines():
        if line.startswith("@ "):
            name, lists = line[2:].split("=")
            names[name.strip()] = lists.split()
        elif line.strip() and not line.startswith(("##", "# ")) and line != "#":
            patterns.append(line)
    return patterns, names


class Pattern:
    def __init__(self, text):
        self.exact = text.startswith("= ")         # e.g. a command, which keeps its small letters
        text = text.removeprefix("= ")
        self.text, self.parts, at = text, [], 0
        for m in SLOT.finditer(text):
            self.parts.append(text[at:m.start()])
            at = m.end()
            self.parts.append(m.group()[0] if m.group() in ("{{", "}}") else m.groups())
        self.parts.append(text[at:])
        self.parts = [p for p in self.parts if p]
        # how much of it is fiddly to type: marks, figures and names that need capitals
        self.fuss = sum(not (c.isalpha() or c in " .,") for p in self.parts if isinstance(p, str) for c in p)
        self.fuss += sum(2 if p[1] in FIGURES else 1 if p[1] in ("name", "town", "day", "month") else 0
                         for p in self.parts if not isinstance(p, str))
        self.literal = set("".join(p for p in self.parts if isinstance(p, str)).lower()) - {" "}
        self.slots = [p for p in self.parts if not isinstance(p, str)]


class Writer:
    def __init__(self, known="", shift=False, rng=None, more_words=()):
        self.words = load_words(*more_words)
        texts, self.names = load_patterns()
        self.patterns = [Pattern(t) for t in texts]
        self.rng = rng or random.Random()
        self.double_space = False
        self.gentle = True              # mostly letters, with marks and figures as often as in ordinary prose
        self.need = {}                  # key -> 0 (easy) to 1 (needs practice)
        self.focus = ""                 # a key that every passage should contain
        self.recent_words, self.recent_patterns = [], []
        self.learn(known, shift)

    def learn(self, known, shift):
        """Say which keys may be used."""
        self.known, self.shift = set(known.lower()), shift
        self.digits = [c for c in "0123456789" if c in self.known]
        self._lists, self._with = {}, {}
        # speech in single quotes, which need no Shift, until double ones have been taught
        self.quote = '"' if '"' in self.known else "'"
        self.usable = [p for p in self.patterns if self._fits(p)]

    def _ok(self, text):
        return self.known.issuperset(text.lower().replace(" ", ""))

    def candidates(self, slot, form=None):
        """Every (word, text) for a slot that can be typed with the known keys."""
        key = slot, form
        if key not in self._lists:
            form = form or ""
            found = {}
            for name in self.names.get(slot, [slot]):
                for e in self.words[name]:
                    if self._ok(e.form(form)):
                        found.setdefault(name, []).append((e.base, e.form(form)))
            # a list named twice in patterns.txt counts double
            self._lists[key] = [found[n] for n in self.names.get(slot, [slot]) if n in found]
        return self._lists[key]

    def _fits(self, p):
        if not self._ok("".join(p.literal).replace('"', self.quote)):
            return False
        for _det, slot, form in p.slots:
            if slot in FIGURES:
                if not self.digits or not self._ok(FIGURE_KEYS.get(slot, "")):
                    return False
            elif slot != "end" and not self.candidates(slot, form):
                return False
        return True

    # -- choosing -------------------------------------------------------------
    def _need(self, text):
        keys = [c for c in text.lower() if c != " "]
        return sum(self.need.get(c, .3) for c in keys) / max(1, len(keys))

    def _word(self, slot, form, target, soft=False):
        lists = self.candidates(slot, form)
        if target:
            with_it = [[w for w in part if target in w[1].lower()] for part in lists]
            with_it = [part for part in with_it if part]
            if not with_it and not soft:
                raise Unfit
            lists = with_it or lists
        choice = self.rng.choice(lists)
        weights = [(.05 + self._need(text) ** 2) * (.02 if base in self.recent_words else 1)
                   for base, text in choice]
        base, text = self.rng.choices(choice, weights)[0]
        self.recent_words = (self.recent_words + [base])[-150:]
        return text

    def _digit_weights(self, digits):
        return [.05 + self.need.get(d, .3) for d in digits]

    def _number(self, low, high):
        """A whole number written with known digits."""
        for _ in range(60):
            n = "".join(self.rng.choices(self.digits, self._digit_weights(self.digits),
                                         k=self.rng.randint(len(str(low)), len(str(high)))))
            if n[0] != "0" and low <= int(n) <= high:
                return int(n)
        raise Unfit

    def _figure(self, kind):
        n = self._number
        if kind == "time":
            return f"{n(1, 12)}:{self._minutes()}"
        if kind == "price":
            return f"{n(1, 999)}.{self._minutes(99)}"
        if kind == "plus":
            a, b = n(2, 99), n(2, 99)
            text = f"{a} + {b} = {a + b}"
        elif kind == "minus":
            a, b = n(2, 99), n(1, 60)
            text = f"{max(a, b)} - {min(a, b)} = {abs(a - b)}"
        elif kind == "product":
            a, b = n(2, 20), n(2, 12)
            text = f"{a} * {b} = {a * b}"
        elif kind == "quotient":
            a, b = n(2, 20), n(2, 12)
            text = f"{a * b} / {b} = {a}"
        else:
            low, high = {"num": (2, 99), "date": (1, 28), "big": (100, 99999), "year": (1100, 2099), "percent": (2, 99)}[kind]
            text = str(n(low, high))
        if not self._ok(text):
            raise Unfit
        return text

    def _minutes(self, most=59):
        for _ in range(60):
            m = "".join(self.rng.choices(self.digits, self._digit_weights(self.digits), k=2))
            if int(m) <= most:
                return m
        raise Unfit

    def _ending(self, target):
        ends = [(c, w) for c, w in ((".", 6), ("!", 1), (";", 1)) if c in self.known]
        if target in [c for c, _ in ends]:
            return target
        if self.gentle and "." in self.known:
            ends = [(".", 1)]
        return self.rng.choices(*zip(*ends))[0] if ends else ""

    def _fill(self, p, target):
        """Fill a pattern; one slot is asked to supply the target key."""
        able = []
        if target and target not in p.literal:
            for i, (_d, slot, form) in enumerate(p.slots):
                if slot in FIGURES:
                    ok = target in self.digits
                elif slot == "end":
                    ok = target in ".!;"
                else:
                    ok = any(target in t.lower() for part in self.candidates(slot, form) for _b, t in part)
                if ok:
                    able.append(i)
            if not able:
                raise Unfit
        chosen, i, out = self.rng.choice(able) if able else -1, -1, []
        for part in p.parts:
            if isinstance(part, str):
                out.append(part)
                continue
            i += 1
            det, slot, form = part
            want = target if i == chosen else ""
            if slot == "end":
                out.append(self._ending(want))
            elif slot in FIGURES:
                out.append(self._figure(slot))
            else:
                text = self._word(slot, form, want)
                if det:
                    text = self._determiner(det, text) + " " + text
                out.append(text)
        return "".join(out).replace('"', self.quote)

    def _determiner(self, det, word):
        options = [article(word)] if det == "a" else [article(word) if d == "a" else d for d in DETERMINERS]
        options = [d for d in options if self._ok(d)]
        if not options:
            raise Unfit
        return self.rng.choice(options)

    def dress(self, text, start=True):
        """Capitals, once Shift has been taught. `start` is false after a semicolon."""
        if not self.shift:
            return text.lower()
        if start:
            text = re.sub(r"^([\"'(]*)([a-z])", lambda m: m[1] + m[2].upper(), text)
        text = re.sub(r"([!?] |(?:^|, )[\"'])([a-z])", lambda m: m[1] + m[2].upper(), text)
        return re.sub(r"\b(monday|tuesday)\b", lambda m: m[1].capitalize(), text)

    def target(self):
        """The key to work on now. Letters matter most, as they do in real typing."""
        keys = sorted(self.known)
        if not keys:
            return ""
        if self.gentle:
            share = lambda c: 1 if c.isalpha() else .15 if c in ".,;" else .06
            need = lambda c: min(self.need.get(c, .3), 1 if c.isalpha() else .5)
        else:
            share = lambda c: 1 if c.isalpha() else .55 if c.isdigit() or c in ".,'?!\"-;" else .3
            need = lambda c: self.need.get(c, .3)
        return self.rng.choices(keys, [share(c) * (.03 + need(c) ** 2) for c in keys])[0]

    # -- writing --------------------------------------------------------------
    def sentence(self, target=None, pattern=None, start=True):
        """One sentence, or "" if there are no patterns for the known keys yet."""
        for _ in range(80):
            key = target or self.target()
            choice = [pattern] if pattern else self.usable
            if not choice:
                return ""
            if not pattern and key and not key.isalpha() and key not in ".!;":
                if key not in self._with:
                    self._with[key] = [p for p in choice if key in p.literal or
                                       key.isdigit() and any(slot in FIGURES for _d, slot, _f in p.slots)]
                choice = self._with[key] or choice
            weights = [(.05 if p in self.recent_patterns else 1) / (1 + p.fuss * self.gentle) ** 2 for p in choice]
            p = self.rng.choices(choice, weights)[0]
            try:
                text = self._fill(p, key)
            except Unfit:
                continue
            if self._ok(text) and (not target or target in text.lower()):
                self.recent_patterns = (self.recent_patterns + [p])[-12:]
                return self.dress(text, start and not p.exact)
        return ""

    def _in_reach(self, key):
        """Can any pattern produce this key yet?"""
        return key.isalpha() or key in self.digits or key in ".!;" or any(key in p.literal for p in self.usable) \
            or any(key in t for p in self.usable for _d, slot, form in p.slots if slot not in FIGURES and slot != "end"
                   for part in self.candidates(slot, form) for _b, t in part)

    def plain(self, length, target=""):
        """Loose words, or groups of keys when there are too few words."""
        lists = ("common", "people", "things", "foods", "beasts", "birds")
        home_only = self.known <= set("asdfjkl;")
        if home_only:
            lists = ("first",)
        # sorted, so that the same seed gives the same text
        pool = sorted({t.lower() for name in lists for lst in self.candidates(name) for _b, t in lst
                       if ((len(t) >= 1 and " " not in t) if home_only else len(t) > 1)})
        out = ""
        while len(out) < length:
            if len(pool) >= 8:
                some = [w for w in pool if target in w] if target and self.rng.random() < .5 else []
                w = self.rng.choices(some or pool, [(.05 + self._need(w) ** 2) * (2 if " " in w else 1) for w in some or pool])[0]
                if out.rstrip(";").endswith(w):
                    continue
            else:
                keys = [c for c in sorted(self.known) if c.isalpha() or c == ";"]
                w = "".join(self.rng.choices(keys, [.1 + self.need.get(c, .3) for c in keys], k=self.rng.randint(2, 4)))
            if ";" in self.known and "." not in self.known and w[-1] != ";" and self.rng.random() < (
                    .5 if target == ";" else .1 + self.need.get(";", 0) / 3):
                w += ";"                     # no sentences to end yet, but the key needs its practice
            out += (" " if out else "") + w
        return out + ";" if target == ";" and ";" not in out else out

    def passage(self, length=80):
        """Enough whole sentences to reach about `length` characters."""
        out = ""
        while len(out) < length * .7:
            # until there are enough patterns for variety, mix in plain words
            s = ""
            key = self.focus if self.focus in self.known and (
                not out or self.rng.random() < (.1 if self.gentle and not self.focus.isalpha() else .4)) else ""
            key = key or self.target()
            if self.rng.random() < len(self.usable) / 8:
                if self._in_reach(key):
                    s = self.sentence(key, start=out[-1:] != ";")
                else:                    # such as "(" before ")" is known: put it in front of some words
                    s = " ".join(key + w for w in self.plain(16).split())
            s = s or self.plain(min(30, length), key)
            if out:
                out += "  " if self.double_space and out[-1] in ".!?" else " "
            out += s
        return out

    def key_drill(self, key, home, groups=5):
        """Getting to know one key against its home key (e.g. 'kiki ikki kiik ...')."""
        base = home + key + home + key
        out = [base]
        for _ in range(max(0, groups - 1)):
            g = list(base)
            for i in (3, 2, 1):
                j = self.rng.randrange(i + 1)
                g[i], g[j] = g[j], g[i]
            out.append("".join(g))
        return " ".join(out)


def wrap(text, width, most=None):
    """Break into lines at spaces, keeping any double spaces inside a line."""
    lines, text = [], text.replace("\n", " ").strip()
    while text and (most is None or len(lines) < most):
        cut = len(text) if len(text) <= width else text.rfind(" ", 0, width + 1)
        if cut <= 0:
            cut = width
        lines.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    return lines
