import os
import random
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from typingtutor import courses as C
from typingtutor import writer as W
from typingtutor.course import (DIGITS, FIRST, GROUPS, HOME_ROW, KEYS, LETTERS, MARKS, OLD_ORDER, PAD_KEYS, STAGES,
                               Course, Run, new_student_path, students, tidy_name)
from typingtutor.writer import Writer, article, ing, many, past, wrap


def fresh(seed=1):
    d = tempfile.TemporaryDirectory()
    c = Course(Path(d.name) / "student-1.json", random.Random(seed))
    c._dir = d
    return c


class Typist:
    def __init__(self, ms=400, slips=0.0, seed=1):
        self.now, self.ms, self.slips, self.rng = 0, ms, slips, random.Random(seed)

    def copy(self, run):
        while not run.done:
            self.now += self.ms
            run.key("\x01" if self.rng.random() < self.slips else run.expected, self.now)
        return run


class Words(unittest.TestCase):
    def test_grammar(self):
        for w, a in {"owl": "an", "unicycle": "a", "umbrella": "an", "hourglass": "an", "honest vet": "an", "honeybee": "a",
                     "ukulele": "a", "unimpressed duke": "an", "university": "a", "x-ray": "an", "yak": "a",
                     "eucalyptus": "a", "useless fig": "a", "usher": "an", "understudy": "an"}.items():
            self.assertEqual(article(w), a, w)
        self.assertEqual([many(w) for w in ("fox", "cherry", "donkey", "finch", "toy")],
                         ["foxes", "cherries", "donkeys", "finches", "toys"])
        self.assertEqual([past(w) for w in ("cry", "bake", "yell", "enjoy")], ["cried", "baked", "yelled", "enjoyed"])
        self.assertEqual([ing(w) for w in ("lie", "bake", "flee", "yell")], ["lying", "baking", "fleeing", "yelling"])
        self.assertEqual(W.Entry("haggle over").form("past"), "haggled over")
        self.assertEqual(W.Entry("run/ran/running").form("past"), "ran")

    def test_every_list_is_sound(self):
        words = W.load_words()
        verbs = ("moves", "rests", "makes", "treats", "says")
        for name, entries in words.items():
            bases = [e.base for e in entries]
            self.assertEqual(len(bases), len(set(bases)), name)
            for path in [W.HERE / "words" / f"{name}.txt"]:
                for w in re.sub(r"^#.*$", "", path.read_text(), flags=re.M).replace("\n", ",").split(","):
                    self.assertIn(w.count("/"), (0, 2) if name in verbs else (0, 1), w)
            self.assertLessEqual(set("".join(bases).lower()), set(KEYS) | {" "}, name)

    def test_short_verbs_double_their_last_letter(self):
        """Regular endings would give "hoped" for "hop"; such verbs need their forms written out."""
        for name in ("moves", "rests", "makes", "treats", "says"):
            for e in W.load_words()[name]:
                verb = e.base.split()[0]
                if re.fullmatch(r"[^aeiou]*[aeiou][bdgklmnprt]", verb) and e.form("ing").split()[0] == verb + "ing":
                    self.fail(verb)

    def test_patterns_name_real_lists(self):
        patterns, names = W.load_patterns()
        self.assertGreater(len(patterns), 120)
        self.assertEqual(len(patterns), len(set(patterns)))
        lists = W.load_words()
        for group in names.values():
            for name in group:
                self.assertIn(name, lists)
        for p in map(W.Pattern, patterns):
            self.assertNotRegex(re.sub(r"\{\{|\}\}", "", "".join(x for x in p.parts if isinstance(x, str) and x not in "{}")), r"[{}]", p.text)
            for _d, slot, _f in p.slots:
                self.assertTrue(slot in W.FIGURES or slot == "end" or slot in names, (slot, p.text))

    def test_every_pattern_works(self):
        w = Writer(KEYS, True, random.Random(2))
        for p in w.patterns:
            for _ in range(15):
                self.assertTrue(w.sentence(pattern=p), p.text)

    def test_only_known_keys(self):
        """At every level: nothing unknown, nothing empty, no line too long."""
        rng = random.Random(5)
        for level in range(len(FIRST), len(KEYS) + 1):
            w = Writer(KEYS[:level], level > 17, rng)
            allowed = set(KEYS[:level]) | {" "}
            for _ in range(60):
                text = w.passage(80)
                self.assertLessEqual(set(text.lower()), allowed, (level, text))
                self.assertGreaterEqual(len(text), 40)
                if level <= 17:
                    self.assertEqual(text, text.lower())
                for width in (26, 44, 64):
                    lines = wrap(text, width)
                    self.assertTrue(all(0 < len(x) <= width for x in lines))
                    self.assertEqual("".join(lines).replace(" ", ""), text.replace(" ", ""))

    def test_articles_and_sums_in_real_sentences(self):
        w = Writer(KEYS, True, random.Random(6))
        for _ in range(6000):
            s = w.sentence()
            for a, word in re.findall(r"\b([Aa]n?) ([a-z][\w-]*)", s):
                if a.lower() != "a" or word not in ("play",):
                    self.assertEqual(a.lower(), article(word), s)
            for x, op, y, z in re.findall(r"(\d+) ([-+*/]) (\d+) = (\d+)", s):
                x, y, z = int(x), int(y), int(z)
                self.assertEqual({"+": x + y, "-": x - y, "*": x * y, "/": x / y if y else 0}[op], z, s)

    def test_hard_keys_turn_up_more(self):
        rare = "zqj7&{"
        count = lambda need: sum(w.passage(80).lower().count(c) for _ in range(250) for c in need)
        for c in rare:
            w = Writer(KEYS, True, random.Random(3))
            w.gentle = False
            w.need = {k: .1 for k in KEYS}
            before = count(c)
            w.need[c] = 1
            self.assertGreater(count(c), before * 1.8, c)

    def test_any_key_can_be_asked_for(self):
        for keys in (LETTERS + MARKS + DIGITS, KEYS):
            w = Writer(keys, True, random.Random(9))
            for k in keys:
                for _ in range(12):
                    self.assertIn(k, w.sentence(k).lower())

    def test_the_first_lessons_use_real_words(self):
        real = {x for name in ("first",) for e in W.load_words()[name] for x in e.base.split()}
        self.assertEqual((FIRST, HOME_ROW), ("asdf", "asdfjkl;"))
        for level in range(4, 9):
            w, seen = Writer(KEYS[:level], rng=random.Random(level)), set()
            w.focus = KEYS[level - 1]
            for _ in range(40):
                text = w.passage(90)
                self.assertLessEqual(set(text.replace(";", " ").split()), real, text)
                self.assertIn(w.focus, text)
                seen.add(text)
            self.assertGreater(len(seen), 35)

    def test_dates_exist(self):
        w = Writer(KEYS, True, random.Random(7))
        p = next(p for p in w.patterns if "{month}" in p.text)
        for _ in range(300):
            self.assertLessEqual(int(re.match(r"On (\d+) ", w.sentence(pattern=p))[1]), 28)

    def test_variety(self):
        w = Writer(KEYS, True, random.Random(4))
        s = [w.sentence() for _ in range(2000)]
        self.assertGreater(len(set(s)), 1995)

    def test_own_words(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "people.txt").write_text("# mine\nAunt Bessie, ,\n")
            w = Writer(KEYS, True, more_words=[d])
            self.assertIn(("Aunt Bessie", "Aunt Bessie"), w.candidates("person")[0])


class Lessons(unittest.TestCase):
    def test_key_order(self):
        self.assertEqual(len(KEYS), len(set(KEYS)))
        self.assertEqual(set(KEYS), {chr(i) for i in range(33, 127)} - {chr(i) for i in range(65, 91)})

    def course(self, ms, slips, most, every=False):
        c, typist, seen, drills = fresh(), Typist(ms, slips), [], 0
        for g in GROUPS if every else ():
            setattr(c, g, True)
        while drills < most and (c.to_come() or c.new_key):
            drills += 1
            new = c.advance()
            if new:
                seen.append(new)
                if new != "shift":
                    c.taught()
            c.prepare()
            text = c.writer.passage(c.length)
            typist.copy(Run(wrap(text, 44), c))
        return c, seen, drills

    def finish(self, ms, slips, every=False):
        c, seen, drills = self.course(ms, slips, 3000, every)
        self.assertEqual("".join(k for k in seen if k != "shift"), c.wanted()[len(FIRST):])
        self.assertEqual(seen.count("shift"), 1)
        self.assertEqual(seen[seen.index("shift") - 1], ".")
        print(f"\n  whole course at {12000 // ms} WPM: {drills} drills")

    def test_whole_course(self):
        self.finish(400, .02)

    def test_whole_course_with_every_symbol(self):
        self.finish(400, .02, True)

    def test_everyday_typing_is_comfortable(self):
        """Once everything is known: nothing rare, and only as many marks and capitals as ordinary prose."""
        from typingtutor.course import Key
        c = fresh()
        c.go_to(KEYS)
        for practised in (LETTERS, KEYS):       # straight from the starting test, and later on
            c.keys = {k: Key(300, .02, 50) for k in practised}
            c.prepare()
            self.comfortable(c)

    def comfortable(self, c):
        text = "".join(c.writer.passage(90) for _ in range(800))
        share = lambda wanted: 100 * sum(map(wanted, text)) / len(text)
        self.assertEqual(share(lambda ch: ch in "".join(list(GROUPS.values())[1:])), 0)
        self.assertLess(share(str.isupper), 2.6)
        self.assertLess(share(lambda ch: not ch.isalpha() and ch not in " .,"), 2)
        for k in c.wanted():
            self.assertIn(k, text.lower())

    def test_choosing_keys(self):
        c = fresh()
        c.go_to(KEYS)
        self.assertEqual(c.known(), LETTERS + MARKS + DIGITS)
        c.keys = {k: __import__("typingtutor.course", fromlist=["Key"]).Key(200, 0, 60) for k in KEYS}
        self.assertEqual(c.advance(), "")
        text = lambda: " ".join(c.writer.passage(90) for _ in range(400))
        self.assertRegex(text(), r"'[A-Z][^\"]+,' \w")                   # speech, in single quotes
        c.double_quotes = True
        c.prepare()
        self.assertEqual(c.advance(), '"')
        c.double_quotes = False                                          # changed my mind before it was taught
        c.prepare()
        self.assertEqual((c.new_key, c.advance()), ("", ""))
        c.double_quotes = True
        c.advance(); c.taught(); c.prepare()
        self.assertRegex(text(), r'"[A-Z][^"]+," \w')
        c.numbers = False
        c.prepare()
        self.assertNotRegex(text(), r"\d")
        c.numbers = True
        self.assertEqual(c.known(), LETTERS + MARKS + DIGITS + '"')       # nothing was forgotten

    def test_progress_from_the_first_version(self):
        import json
        c = fresh()
        c.save()
        d = json.loads(c.path.read_text())
        for k in ("met", "phrases", *GROUPS):
            del d[k]
        for level, keys in ((20, OLD_ORDER[:20]), (68, LETTERS + MARKS + DIGITS)):
            d["level"] = level
            c.path.write_text(json.dumps(d))
            self.assertEqual(set(Course(c.path).known()), set(keys))

    def test_stories_follow_the_choice(self):
        from typingtutor.pages import simpler, stories
        c = fresh()
        for text in stories().values():
            self.assertLessEqual(set(simpler(text, c).lower()) - {" "}, set(c.wanted()))
        c.double_quotes = c.colons = True
        self.assertEqual(simpler(text, c), text)

    def test_whole_course_slowly(self):
        self.finish(1100, .04)

    def test_a_careless_typist_is_held_back(self):
        c, seen, _ = self.course(300, .3, 120)
        self.assertLess(len(seen), 4)

    def test_placement(self):
        text = (W.HERE / "placement.txt").read_text()
        for ms, slips, level in ((1500, 0, FIRST), (300, .4, FIRST), (240, .02, LETTERS + MARKS + DIGITS)):
            c = fresh()
            c.place(Typist(ms, slips).copy(Run(wrap(text, 64), c)))
            self.assertEqual(c.met, level)
        c, run = fresh(), Run(wrap(text, 64))
        t = Typist()
        while not run.done:                                       # letters fast, everything else slowly
            t.now += 250 if run.expected.isalpha() or run.expected in " \n.,'\"?!():-" else 3000
            run.key(run.expected, t.now)
        self.assertEqual(c.place(run), STAGES[3][0])

    def test_scoring(self):
        run = Run(["fjdk fjdk"])
        for i, ch in enumerate("fjxk fjdk\n"):
            run.key(ch, 1000 + i * 200)
        self.assertEqual((run.good, run.bad, run.accuracy, run.wpm), (9, 1, 90, 60))
        slow = Run(["fjdk"])
        for i, ch in enumerate("fjx\bdk\n"):
            slow.key(ch, i * 200)
        self.assertEqual((slow.bad, slow.good), (0, 5))
        self.assertLess(slow.wpm, 60)
        self.assertEqual(slow.key("f", 0), None)

    def test_save_and_restore(self):
        c = fresh()
        c.name, c.goal, c.double_space, c.flush = "Zara", 45, True, True
        c.sidebar_left = c.deep = c.swap_dark = True
        c.hands = "always"
        c.go_to(KEYS[:30])
        Typist().copy(Run(["jam zoo jam"], c))
        c.save(); c.save()
        d = Course(c.path)
        self.assertEqual((d.name, d.goal, d.met, d.shift, d.double_space), ("Zara", 45, KEYS[:30], True, True))
        self.assertTrue(d.flush and d.sidebar_left and d.deep and d.swap_dark and not d.swap_light )
        self.assertEqual(d.hands, "always")
        self.assertEqual(d.history.rows, c.session.rows)
        self.assertEqual(d.key("j").presses, c.key("j").presses)
        self.assertEqual(d.session.rows, {})

    def test_what_comes_next(self):
        c = fresh()
        self.assertEqual([c.state(k) for k in "aj%"], ["practising", "to come", ""])
        self.assertEqual(c.next_step()[0], "practise")
        for n in range(200):                       # it always foretells what advance() does
            what, keys = c.next_step()
            new = c.advance()
            self.assertEqual(new, {"new": keys, "shift": "shift"}.get(what, ""))
            if new and new != "shift":
                c.taught()
            if what == "done":
                break
            for k in c.known():
                for _ in range(12):
                    c.record(k, True, 300)
        self.assertEqual((what, set(map(c.state, c.wanted()))), ("done", {"settled"}))

    def test_stages(self):
        c = fresh()
        self.assertEqual(c.stages()[:2], [("The first four keys", 4, 4), ("Home row", 4, 8)])
        self.assertEqual(c.stages()[-1][2], len(c.wanted()))
        c.numbers = False                          # then the last stage would add nothing
        self.assertEqual(len(c.stages()), 4)

    def test_damaged_files_are_kept(self):
        for text in ("{oops", "[]", '{"name": "x"}'):
            c = fresh()
            c.path.write_text(text)
            self.assertEqual(Course(c.path).met, FIRST)
            self.assertEqual(c.path.with_suffix(".damaged").read_text(), text)

    def test_double_space(self):
        c = fresh()
        c.go_to(LETTERS)
        text = lambda: "\n".join(c.writer.passage(200) for _ in range(40))
        self.assertNotIn("  ", text())
        c.double_space = True
        c.prepare()
        self.assertIn(".  ", text())

    def test_keypad(self):
        c, typist = fresh(), Typist(300)
        for _ in range(400):
            new = c.advance_pad()
            if new:
                self.assertIn(new, c.pad_drill(new)[0])
            line = c.pad_line()
            self.assertLessEqual(set(line), set(c.known(True)) | {" "})
            self.assertLessEqual(len(line), 30)
            typist.copy(Run([line], c, pad=True))
        self.assertEqual(c.known(True), PAD_KEYS)

    def test_students(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, TYPINGTUTOR_DATA=d):
            self.assertEqual(students(), [])
            for name in ("Noor", "Kofi"):
                c = Course()
                c.name = tidy_name(f"  {name} ")
                c.save()
            self.assertEqual({s["name"] for s in students()}, {"Noor", "Kofi"})
            self.assertIsNone(tidy_name("noor"))
            self.assertEqual(new_student_path().name, "student-3.json")
            self.assertEqual(Path(d) / "TypingTutor", new_student_path().parent)


class Courses(unittest.TestCase):
    # one test for each course, as they are slow and run-tests.sh runs several at once
    def test_touch_exercises(self):
        self.sound(C.TOUCH)

    def test_speed_exercises(self):
        self.sound(C.SPEED)

    def test_number_exercises(self):
        self.sound(C.COURSES["numbers"])

    def test_mark_exercises(self):
        self.sound(C.COURSES["marks"])

    def test_keypad_exercises(self):
        self.sound(C.COURSES["keypad"])

    def sound(self, info):
        """Every exercise has text, made only of the keys its lesson allows, and is about its keys."""
        c = fresh()
        for x in info.lessons:
            for step in x.steps:
                if step in ("keys", "story"):
                    continue
                before = c.writer.known, c.met
                for _ in range(12):
                    lines, columns = C.write(c, info, x, step)
                    text, where = "".join(lines), (info.id, x.title, step, lines)
                    self.assertTrue(lines and all(0 < len(y) < columns for y in lines), where)
                    self.assertLessEqual(set(text.lower()) - {" "}, set(x.scope), where)
                    if not info.pad and len(x.keys) < 8:
                        self.assertLessEqual(set(x.keys), set(text.lower()), where)
                    if x.capitals or not x.shift:
                        self.assertEqual(x.capitals, text != text.lower(), where)
                    self.assertLess(len(lines), 14, where)
                self.assertEqual((c.writer.known, c.met), before)

    def test_ids_and_keys(self):
        for info in C.COURSES.values():
            ids = [x.id for x in info.lessons]
            self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual("".join(x.keys for x in C.TOUCH.lessons), LETTERS + MARKS)
        self.assertEqual("".join(x.keys for x in C.COURSES["keypad"].lessons), PAD_KEYS)
        self.assertEqual("".join(x.keys for x in C.COURSES["marks"].lessons), "".join(list(GROUPS.values())[1:]))
        from typingtutor.pages import stories
        self.assertEqual(len(C.COURSES["stories"].lessons), len(stories()))

    def test_working_through(self):
        for info in C.COURSES.values():
            c, met, count = fresh(), set(FIRST), 0
            while todo := C.next_exercise(c, info):
                C.finish(c, info, *todo)
                self.assertGreaterEqual(set(c.met), met)
                met, count = set(c.met), count + 1
            self.assertEqual(count, sum(len(x.steps) for x in info.lessons))
            self.assertEqual(met, set(LETTERS + MARKS if info is C.TOUCH else FIRST))
            self.assertEqual(c.shift, info is C.TOUCH)
            self.assertEqual(c.known(True) == PAD_KEYS, info.pad)

    def test_going_back_forgets_nothing(self):
        c = fresh()
        c.go_to(KEYS)
        met = c.met
        self.assertEqual(C.progress(c, C.TOUCH), (13, 13))      # known already, so nothing to do again
        self.assertIsNone(C.next_exercise(c, C.TOUCH))
        for step in C.TOUCH.lessons[0].steps:
            C.finish(c, C.TOUCH, C.TOUCH.lessons[0], step)
        self.assertEqual((c.met, c.shift), (met, True))

    def test_order(self):
        first, second = C.TOUCH.lessons[:2]
        self.assertEqual(C.following(C.TOUCH, first, "keys"), (first, "drill"))
        self.assertEqual(C.following(C.TOUCH, first, "text"), (second, "keys"))
        self.assertIsNone(C.following(C.TOUCH, C.TOUCH.lessons[-1], "text"))

    def test_weakest(self):
        c = fresh()                                # the lesson's keys, though none of them has been met
        self.assertEqual(set(C.weakest(c, C.TOUCH, C.TOUCH.lessons[1], "a needed fad")), set("en"))
        marks = C.COURSES["marks"]
        self.assertEqual(C.weakest(c, marks, marks.lessons[0], "oh!"), "!")
        self.assertEqual(C.weakest(c, C.SPEED, C.SPEED.lessons[-1], "sad"), "ads")

    def test_kept(self):
        import json
        c = fresh()
        c.course_id = "speed"
        C.finish(c, C.SPEED, C.SPEED.lessons[0], "drill")
        c.save()
        d = Course(c.path)
        self.assertEqual((d.course_id, d.finished), ("speed", {"speed": ["home drill"]}))
        old = json.loads(c.path.read_text())
        del old["course_id"], old["finished"]                   # saved before there were courses
        c.path.write_text(json.dumps(old))
        d = Course(c.path)
        self.assertEqual((d.course_id, d.finished), ("", {}))
        d.course_id = "touch"
        d.reset()
        self.assertEqual(d.course_id, "")


class Game(unittest.TestCase):
    def test_rounds(self):
        from typingtutor.game import LIVES, Battle
        c, rng, said = fresh(), random.Random(2), []
        c.go_to(LETTERS + MARKS + DIGITS)
        b = Battle(c.writer, said.append, rng)
        while b.round < 5:
            what = b.tick(.05)
            b.lives = max(b.lives, 2)
            if what == "round":
                b.bonus()
                b.next_round()
            self.assertLessEqual(sum(i.kind != "word" for i in b.invaders), 1)
            if b.invaders and rng.random() < .04:
                inv = b.target or rng.choice(b.invaders)
                b.type(inv.word[inv.typed])
        self.assertLessEqual({"firecracker", "coach", "quiet", "landed", "hit"}, set(said))
        b.type("\x7f")
        self.assertEqual(said[-1], "miss")
        self.assertLessEqual(b.lives, LIVES)

    def test_only_keys_met_so_far(self):
        from typingtutor.game import Battle
        for n in range(len(FIRST), len(HOME_ROW) + 3):
            c = fresh(n)
            c.go_to(LETTERS[:n])
            b = Battle(c.writer, rng=random.Random(n))
            b.round = 3                         # words, firecrackers and coaches
            seen, kinds = set(), set()
            for _ in range(400):
                b.invaders = []
                inv = b._spawn()
                seen |= set(inv.word)
                kinds.add(inv.kind)
            self.assertLessEqual(seen, set(LETTERS[:n]))
            self.assertGreaterEqual(seen, set(LETTERS[:n]) - {";"})
            self.assertEqual(kinds, {"word", "firecracker", "coach"})

    def test_scoring_and_the_end(self):
        from typingtutor.game import Battle, Invader, word_score
        c = fresh()
        b = Battle(c.writer)
        self.assertEqual(word_score("abc"), 60)
        b.invaders = [Invader("dad", .5, .1, 0, .1)]
        for ch in "dad":
            self.assertTrue(b.type(ch))
        self.assertEqual((b.score, b.invaders), (60, []))
        self.assertFalse(b.type("z"))
        self.assertEqual(b.score, 50)
        b.invaders = [Invader("fad", .5, .1, 0, .1, "coach")]
        for ch in "fad":
            self.assertTrue(b.type(ch))
        self.assertEqual(b.score, 50 + 120)
        b.invaders = [Invader("k", .5, .1, 0, .1, "firecracker")]
        self.assertTrue(b.type("k"))
        self.assertEqual(b.score, 50 + 120 + 50)
        what = None
        while not what:
            what = b.tick(.1)
        self.assertEqual((what, b.lives), ("over", 0))

    def test_mail_coaches_come_from_both_sides_and_cost_nothing(self):
        from typingtutor.game import Battle
        b = Battle(fresh().writer, rng=random.Random(4))
        b.round, sides = 3, set()
        for _ in range(300):
            b.invaders = []
            coach = b._spawn()
            if coach.kind != "coach":
                continue
            sides.add(coach.vx > 0)
            b.invaders, b.to_come, lives, time = [coach], 1, b.lives, 0
            b.wait = 1e9
            while b.invaders:
                self.assertTrue(0 <= coach.x <= 1)
                b.tick(.1)
                time += .1
            self.assertTrue(11 < time < 14, time)
            self.assertEqual((b.lives, b.misses, b.score), (lives, 0, 0))
        self.assertEqual(sides, {True, False})

    def test_a_game_can_start_at_a_later_round_and_it_is_remembered(self):
        from typingtutor.game import Battle
        c = fresh()
        self.assertEqual(c.start_round, 1)
        b = Battle(c.writer, start=5)
        self.assertEqual((b.round, b.to_come), (5, 30))
        c.start_round = 5
        c.save()
        self.assertEqual(Course(c.path).start_round, 5)

    def test_tunes(self):
        from typingtutor.sound import LEVEL, MUSIC, RATE, TUNES, render
        self.assertEqual(set(TUNES), {"firecracker", "coach", "landed", "hit", "miss"})
        for name, tune in TUNES.items():
            s = render(tune)
            self.assertTrue(1000 < max(s) < 2 * LEVEL, name)
            self.assertEqual(name in MUSIC, len(s) / RATE > 2, name)

    def test_key_drill_alternating(self):
        w = Writer(LETTERS, True, random.Random(3))
        drill = w.key_drill("i", "k", 5)
        groups = drill.split()
        self.assertEqual(len(groups), 5)
        self.assertEqual(groups[0], "kiki")
        for g in groups:
            self.assertEqual(sorted(g), ["i", "i", "k", "k"])

    def test_stories(self):
        from typingtutor.pages import HERE, stories
        self.assertEqual(len(stories()), 5)
        for text in [*stories().values(), (HERE / "placement.txt").read_text()]:
            self.assertLessEqual(set(text.lower()) - {" ", "\n"}, set(KEYS))
            self.assertLess(len(wrap(text, 64)), 14)


class Themes(unittest.TestCase):
    def test_new_students_follow_the_system_and_others_keep_their_theme(self):
        c = fresh()
        self.assertEqual(c.theme, "system")
        c.theme = "midnight"
        c.save()
        self.assertEqual(Course(c.path).theme, "midnight")


class Chart(unittest.TestCase):
    def test_keys_to_press(self):
        from typingtutor.widgets import pad_presses, presses
        for c, keys in {"a": [("a", "a")], "J": [("j", "j"), ("Left Shift", "a")],
                        "D": [("d", "d"), ("Right Shift", ";")], "^": [("6", "j"), ("Left Shift", "a")],
                        "%": [("5", "f"), ("Right Shift", ";")], "?": [("/", ";"), ("Left Shift", "a")],
                        " ": [(" ", "")], "\n": [("Enter", ";")], "": [], "\u00e9": [], "\u00c9": []}.items():
            self.assertEqual(presses(c), keys, c)
        for c, keys in {"5": [("5", "5")], "0": [("0", "5")], ".": [(".", "6")], "+": [("+", "+")], "": []}.items():
            self.assertEqual(pad_presses(c), keys, c)

    def test_hands_come_with_new_keys_at_first(self):
        c = fresh()
        self.assertEqual(c.hands, "new")
        c.hands = True                             # not one of the choices
        c.save()
        self.assertEqual(Course(c.path).hands, "new")

    def test_fingers_reach_press_and_return(self):
        from typingtutor import hands
        rest = {name: f[0] for name, f in hands.fingers().items()}
        self.assertEqual(sorted(rest), sorted("asdf<>jkl;"))
        self.assertEqual(rest["j"], (8.25, 2.6))
        self.assertEqual(sorted(hands.fingers(True)), sorted("456+>"))
        goals = {"f": (6, 1.6), ";": (12.75, 3.6)}                   # T with the right Shift
        at = lambda t, tips=rest: hands.place(tips, rest, goals, t)
        self.assertEqual(at(0), (rest, {}))
        self.assertEqual(at(.1)[0]["f"], rest["f"])                  # Shift goes first
        self.assertNotEqual(at(.1)[0][";"], rest[";"])
        tips, presses = at(hands.LATE + hands.REACH + .1)
        self.assertEqual({n: tips[n] for n in goals}, goals)
        self.assertIn("f", presses)
        self.assertEqual(tips["a"], rest["a"])
        self.assertEqual(at(hands.CYCLE - .1)[0], rest)              # back home, before showing it again
        self.assertEqual(at(0, dict(rest, k=(9, 1)))[0]["k"], (9, 1))       # no jump from the last key
        end = at(hands.CYCLE * hands.TIMES + 1)[0]
        self.assertEqual({n: end[n] for n in goals}, goals)
        self.assertTrue(hands.done(hands.CYCLE * hands.TIMES))

    def test_the_hand_is_lifted_to_the_figures(self):
        from typingtutor import hands
        rest = {name: f[0] for name, f in hands.fingers().items()}
        three = hands.together(rest, {"d": (3.5, .6)})
        self.assertEqual(three["d"], (3.5, .6))
        self.assertEqual(three["f"], (5, 1.6))                       # over R
        self.assertNotIn("j", three)
        one = hands.together(rest, {"a": (1.5, .6)})
        self.assertEqual(one["f"], rest["f"])                        # stays on its bump
        self.assertLess(one["s"][1], rest["s"][1])
        self.assertEqual(list(hands.together(rest, {"d": (4, 1.6)})), ["d"])        # E is near enough
        _tips, presses = hands.place(rest, rest, {"d": (3.5, .6)}, hands.REACH + .1)
        self.assertEqual(list(presses), ["d"])


if __name__ == "__main__":
    unittest.main()
