"""The main window: home, lessons, tests, report, game and preferences."""
import datetime
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk, Pango

from . import APP_ID, NAME, VERSION
from .course import GROUPS, HOME_ROW, STAGES, Course, percent, students, tidy_name, wpm
from .game import GamePage
from .pages import HERE, KeypadPage, LessonPage, OneKeyPage, PlacementPage, TestPage, key_name, simpler, stories
from .sound import Speaker
from .widgets import KeyGraph, legend


def row(title, subtitle, action, icon="go-next-symbolic"):
    r = Adw.ActionRow(title=GLib.markup_escape_text(title), subtitle=GLib.markup_escape_text(subtitle),
                      activatable=True)
    r.add_suffix(Gtk.Image(icon_name=icon))
    r.connect("activated", lambda _r: action())
    return r


def group(page, *rows, title="", description=""):
    g = Adw.PreferencesGroup(title=title, description=description)
    for r in rows:
        g.add(r)
    page.add(g)
    return g


def value_row(title):
    r, label = Adw.ActionRow(title=title), Gtk.Label(css_classes=["numeric"])
    r.add_suffix(label)
    return r, label


def boxed_list():
    return Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)


class Window(Adw.ApplicationWindow):
    def __init__(self, application, course):
        super().__init__(application=application, title=NAME, default_width=940, default_height=700)
        self.course = course
        self.speaker = Speaker(lambda: self.course.sound, self.error_bell)
        self.nav = Adw.NavigationView()
        self.nav.connect("pushed", lambda _n: self.speaker.hush())
        self.toasts = Adw.ToastOverlay(child=self.nav)
        self.set_content(self.toasts)
        self.set_size_request(360, 420)

        self.tabs = Adw.ViewStack()
        for name, label, icon, build in (
                ("home", "Home", "avatar-default-symbolic", self._home),
                ("lessons", "Lessons", "input-keyboard-symbolic", self._lessons),
                ("tests", "Tests", "document-edit-symbolic", self._tests),
                ("report", "Report", "view-list-symbolic", self._report),
                ("game", "Game", "input-gaming-symbolic", self._game)):
            self.tabs.add_titled_with_icon(build(), name, label, icon)
        view = Adw.ToolbarView(content=self.tabs)
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.ViewSwitcher(stack=self.tabs, policy=Adw.ViewSwitcherPolicy.WIDE))
        menu = Gio.Menu()
        for label, act in (("Preferences", "app.preferences"), ("Help", "app.help"), (f"About {NAME}", "app.about")):
            menu.append(label, act)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True,
                                       tooltip_text="Main Menu"))
        view.add_top_bar(header)
        bar = Adw.ViewSwitcherBar(stack=self.tabs)
        view.add_bottom_bar(bar)
        self.nav.add(Adw.NavigationPage(child=view, title=NAME))
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 860sp"))
        narrow.add_setter(header, "title-widget", GObject.Value(Gtk.Widget, None))
        narrow.add_setter(bar, "reveal", True)
        self.add_breakpoint(narrow)
        self.refresh()
        self.connect("close-request", self._closing)

    def _closing(self, _w):
        self.speaker.close()
        if self.course.name or self.course.started:
            self.course.save()

    # -- students -------------------------------------------------------------
    def greet(self):
        """On starting: ask for a name if there is none, then where to begin."""
        if not self.course.name:
            self.ask_name(self._named)
        elif not self.course.started:
            self.welcome()

    def _named(self, name):
        if name:
            self.course.name = name
            self.course.save()
            self.refresh()
        if not self.course.started:
            self.welcome()

    def ask_name(self, then):
        """Calls then(name), or then("") if the question is dismissed."""
        d = Adw.AlertDialog(heading="What should we call you?",
                            body="Lessons, tests and scores are kept separately for each person.")
        entry = Gtk.Entry(activates_default=True, max_length=40)
        entry.update_property([Gtk.AccessibleProperty.LABEL], ["Your name"])
        taken = Gtk.Label(label="Somebody here already goes by that name.", css_classes=["error"], wrap=True,
                          visible=False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.append(entry)
        box.append(taken)
        d.set_extra_child(box)
        d.add_response("cancel", "Cancel")
        d.add_response("ok", "Continue")
        d.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        d.set_default_response("ok")
        d.set_close_response("cancel")

        def changed(*_a):
            name = tidy_name(entry.get_text())
            taken.set_visible(name is None)
            d.set_response_enabled("ok", bool(name))
        entry.connect("changed", changed)
        changed()
        d.connect("response", lambda _d, r: then(tidy_name(entry.get_text()) or "" if r == "ok" else ""))
        d.present(self)
        entry.grab_focus()

    def _add_student(self, name):
        if name and not self.course.path.exists():
            self._named(name)                  # the very first student
        elif name:
            c = Course()
            c.name = name
            c.save()
            self.switch_to(c.path)

    def _remove_student(self, s):
        ask = Adw.AlertDialog(heading=f"Remove {s['name'] or 'this student'}?",
                              body="Everything saved for them will be deleted.")
        ask.add_response("no", "Cancel")
        ask.add_response("yes", "Remove")
        ask.set_response_appearance("yes", Adw.ResponseAppearance.DESTRUCTIVE)

        def done(_d, answer):
            if answer == "yes":
                s["path"].unlink(missing_ok=True)
                self.refresh()
        ask.connect("response", done)
        ask.present(self)

    def switch_to(self, path):
        if path != self.course.path:
            self.course.save()
            self.speaker.stop()
            self.course = Course(path)
            self.course.save()                 # now the latest, so first next time
            self.refresh()
        if not self.course.started:
            self.welcome()

    def welcome(self):
        d = Adw.AlertDialog(heading=f"Welcome to {NAME}",
                            body="If you are new to typing, start with the first four keys. If you type already, "
                                 "copy a short text and the lessons will begin where you need them.")
        d.add_response("test", "I Type Already")
        d.add_response("start", "First Four Keys")
        d.set_response_appearance("start", Adw.ResponseAppearance.SUGGESTED)
        d.set_default_response("start")
        d.set_close_response("later")

        def done(_d, answer):
            if answer == "test":
                self.nav.push(PlacementPage(self))
            elif answer == "start":
                self.course.started = True
                self.open_lesson()
        d.connect("response", done)
        d.present(self)

    # -- tabs -----------------------------------------------------------------
    def _home(self):
        page = Adw.PreferencesPage()
        self.avatar = Adw.Avatar(size=64, show_initials=True)
        self.name_label = Gtk.Label(css_classes=["title-1"], xalign=0, hexpand=True, wrap=True,
                                    wrap_mode=Pango.WrapMode.WORD_CHAR)
        self.go = Gtk.Button(valign=Gtk.Align.CENTER, css_classes=["pill", "suggested-action"])
        self.go.connect("clicked", lambda _b: self.open_lesson() if self.course.started else self.welcome())
        box = Gtk.Box(spacing=18)
        for child in (self.avatar, self.name_label, self.go):
            box.append(child)
        group(page, box)
        self.level_row = Adw.ActionRow(title="Keys you know")
        self.level_bar = Gtk.LevelBar(valign=Gtk.Align.CENTER, width_request=160)
        self.level_row.add_suffix(self.level_bar)
        self.home_rows = {n: value_row(n) for n in ("Speed", "Accuracy", "Latest test", "Best Moth Watch")}
        group(page, self.level_row, *(r for r, _l in self.home_rows.values()), title="How it is going")
        self.student_list = boxed_list()
        group(page, self.student_list, title="Students")
        return page

    def _lessons(self):
        page = Adw.PreferencesPage()
        group(page,
              row("Lesson", "Freshly invented sentences, using the keys you know", self.open_lesson),
              row("One key", "A little extra help with a key you choose", self.choose_key),
              row("Number pad", "Figures with your right hand", lambda: self.nav.push(KeypadPage(self))),
              title="Lessons")
        return page

    def _tests(self):
        page = Adw.PreferencesPage()
        self.whole_row = row(TestPage.WHOLE, "The entire keyboard", lambda: self.open_test(TestPage.WHOLE))
        group(page,
              row("My keys", "Sentences using only what you have learned", lambda: self.open_test("My keys")),
              row(TestPage.CHOSEN, "Including those your lessons have not reached",
                  lambda: self.open_test(TestPage.CHOSEN)),
              row("Number pad", "Six lines of figures", lambda: self.nav.push(KeypadPage(self, True))),
              self.whole_row,
              title="Tests", description="Each result is added to your report")
        group(page, *(row(name, text[:70].rsplit(" ", 1)[0].rstrip(".,") + "…", lambda n=name, t=text: self.open_test(n, simpler(t, self.course)))
                      for name, text in stories().items()), title="Stories")
        group(page, row("Open a text file…", "Type something of your own", self.open_file, "document-open-symbolic"))
        return page

    def _report(self):
        page = Adw.PreferencesPage()
        self.report_rows = {n: value_row(n) for n in ("Speed", "Accuracy", "Keys at your goal")}
        group(page, *(r for r, _l in self.report_rows.values()), title="Overall")
        self.graphs = []
        for name, unit, top in (("Speed", "WPM", 40), ("Accuracy", "%", 100)):
            graph = KeyGraph(unit, top)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"])
            box.append(legend())
            box.append(Gtk.ScrolledWindow(child=graph, vscrollbar_policy=Gtk.PolicyType.NEVER, margin_bottom=6))
            group(page, box, title=f"{name} of each key")
            self.graphs.append(graph)
        self.test_list = boxed_list()
        group(page, self.test_list, title="Tests")
        return page

    def _game(self):
        page = Adw.PreferencesPage()
        group(page, row("Moth Watch", "Guard the lamps by typing what the moths bring",
                        lambda: self.nav.push(GamePage(self)), "media-playback-start-symbolic"), title="Game")
        self.score_list = boxed_list()
        group(page, self.score_list, title="Best watches")
        return page

    def refresh(self):
        c, known = self.course, self.course.known()
        self.avatar.set_text(c.name)
        self.name_label.set_text(c.name or "Hello")
        self.go.set_label("Next Lesson" if c.started else "Begin")
        self.level_row.set_subtitle(f"{len(known)} of {len(c.wanted())}, most recently {GLib.markup_escape_text(key_name(known[-1]))}")
        self.whole_row.set_visible(c.programming)
        self.level_bar.set_max_value(len(c.wanted()))
        self.level_bar.set_value(len(known))
        for graph, what in zip(self.graphs, ("wpm", "accuracy")):
            graph.set_rows([(key_name(k), getattr(c.session, what)(k), getattr(c.history, what)(k)) for k in known],
                           c.goal if what == "wpm" else None)
        good, bad, ms = (a + b for a, b in zip(c.session.total(), c.history.total()))
        speed, right = (f"{wpm(good + bad, ms)} WPM", f"{percent(good, bad)}%") if good + bad else ("–", "–")
        test = c.tests[-1] if c.tests else None
        best = c.scores[0] if c.scores else None
        for name, value, note in (
                ("Speed", speed, f"Your goal is {c.goal} WPM"), ("Accuracy", right, ""),
                ("Latest test", f"{test['wpm']} WPM   {test['accuracy']}%" if test else "–",
                 f"{test['kind']}, {test['date']}" if test else ""),
                ("Best Moth Watch", str(best["score"]) if best else "–",
                 f"Night {best['night']}, {best['date']}" if best else "")):
            r, label = self.home_rows[name]
            label.set_text(value)
            r.set_subtitle(GLib.markup_escape_text(note))
        for name, value in (("Speed", speed), ("Accuracy", right),
                            ("Keys at your goal", f"{c.at_goal()} of {len(known)}")):
            self.report_rows[name][1].set_text(value)
        self._show_students()
        self._show_tests()
        self._show_scores()

    def _show_students(self):
        self.student_list.remove_all()
        everyone = sorted(students(), key=lambda s: s["name"].casefold())
        for s in everyone if len(everyone) > 1 else ():
            here = s["path"] == self.course.path
            when = datetime.date.fromtimestamp(s["when"]).isoformat()
            r = Adw.ActionRow(title=GLib.markup_escape_text(s["name"] or "No name"), activatable=not here,
                              subtitle="Here now" if here else f"{s['level']} keys, last seen {when}")
            r.add_prefix(Adw.Avatar(size=32, text=s["name"], show_initials=True))
            if here:
                r.add_suffix(Gtk.Image(icon_name="object-select-symbolic"))
            else:
                b = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, css_classes=["flat"],
                               tooltip_text=f"Remove {s['name']}")
                b.connect("clicked", lambda _b, s=s: self._remove_student(s))
                r.add_suffix(b)
                r.connect("activated", lambda _r, s=s: self.switch_to(s["path"]))
            self.student_list.append(r)
        new = Adw.ButtonRow(title="Add a Student…", start_icon_name="list-add-symbolic")
        new.connect("activated", lambda _r: self.ask_name(self._add_student))
        self.student_list.append(new)

    def _show_tests(self):
        self.test_list.remove_all()
        for t in reversed(self.course.tests[-30:]):
            parts = [f"{name} {t[k]}" for k, name in
                     (("letter", "letters"), ("number", "figures"), ("symbol", "symbols")) if t[k]]
            r = Adw.ActionRow(title=GLib.markup_escape_text(t["kind"]), subtitle=" · ".join([t["date"], *parts]))
            r.add_suffix(Gtk.Label(label=f"{t['wpm']} WPM   {t['accuracy']}%", css_classes=["numeric"]))
            self.test_list.append(r)
        if not self.course.tests:
            self.test_list.append(Adw.ActionRow(title="Nothing here yet"))

    def _show_scores(self):
        self.score_list.remove_all()
        table = [(s, self.course.name) for s in self.course.scores]
        table += [(s, other["name"]) for other in students() if other["path"] != self.course.path
                  for s in other["scores"]]
        for s, name in sorted(table, key=lambda t: -t[0]["score"])[:10]:
            self.score_list.append(Adw.ActionRow(title=str(s["score"]), subtitle=GLib.markup_escape_text(
                " · ".join(filter(None, (name, f"night {s['night']}", s["date"]))))))
        if not table:
            self.score_list.append(Adw.ActionRow(title="The lamps are waiting"))

    # -- doing things ---------------------------------------------------------
    def open_lesson(self):
        self.nav.push(LessonPage(self))

    def open_test(self, name, text=None):
        self.nav.push(TestPage(self, name, text))

    def open_file(self):
        def chosen(d, res):
            try:
                f = d.open_finish(res)
            except GLib.Error:
                return
            try:
                text = Path(f.get_path()).read_text("utf-8").replace("\t", " ").strip()
            except (OSError, UnicodeDecodeError, TypeError):
                text = ""
            if text:
                self.open_test(f.get_basename(), text)
            else:
                self.toasts.add_toast(Adw.Toast(title="There is no plain text in that file"))
        Gtk.FileDialog(title="Choose a Text File").open(self, None, chosen)

    def choose_key(self):
        dialog = Adw.Dialog(title="Which Key?", content_width=520)
        view = Adw.ToolbarView()
        view.add_top_bar(Adw.HeaderBar())
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=12, homogeneous=True,
                           margin_start=12, margin_end=12, margin_top=6, margin_bottom=18)
        for c in self.course.wanted()[len(HOME_ROW):]:
            b = Gtk.Button(label=key_name(c))
            b.connect("clicked", lambda _b, k=c: (dialog.close(), self.nav.push(OneKeyPage(self, k))))
            flow.append(b)
        view.set_content(flow)
        dialog.set_child(view)
        dialog.present(self)

    def preferences(self):
        c = self.course
        dialog, page = Adw.PreferencesDialog(), Adw.PreferencesPage()
        entry = Adw.EntryRow(title="Name", text=c.name, show_apply_button=True)

        def rename(_e):
            name = tidy_name(entry.get_text(), c.path)
            if name:
                c.name = name
                c.save()
                self.refresh()
            else:
                dialog.add_toast(Adw.Toast(title="Somebody here already goes by that name" if name is None
                                           else "A name needs at least one letter"))
            if entry.get_text() != c.name:
                GLib.idle_add(lambda: entry.set_text(c.name))
        entry.connect("apply", rename)

        def spin(title, sub, attr, low, high, step):
            r = Adw.SpinRow.new_with_range(low, high, step)
            r.set_title(title)
            r.set_subtitle(sub)
            r.set_value(getattr(c, attr))
            r.connect("notify::value", lambda w, _s: (setattr(c, attr, int(w.get_value())), self.refresh()))
            return r

        def switch(title, sub, attr):
            r = Adw.SwitchRow(title=title, subtitle=GLib.markup_escape_text(sub), active=getattr(c, attr))
            r.connect("notify::active", lambda w, _s: (setattr(c, attr, w.get_active()), c.prepare(), self.refresh(),
                                                       None if c.sound else self.speaker.stop()))
            return r
        group(page, entry, title="Student")
        group(page,
              spin("Speed goal", "Words per minute", "goal", 10, 150, 5),
              spin("Drills in a lesson", "", "drills", 1, 40, 1),
              spin("Length of a drill", "Roughly, in characters", "length", 40, 240, 10),
              switch("Two spaces after a sentence", "For those who learned on a typewriter", "double_space"),
              switch("Sound", "For slips and for the game", "sound"),
              switch("Always show the keyboard", "Otherwise it appears with each new key", "show_keyboard"),
              title="Practice")
        group(page,
              switch("Numbers", GROUPS["numbers"], "numbers"),
              switch("Exclamation mark, colon and brackets", "  ".join(GROUPS["colons"]), "colons"),
              switch("Double quotes", "Hard work before a capital; without them, speech uses 'single' quotes",
                     "double_quotes"),
              switch("Money, email and office", "  ".join(GROUPS["money"]), "money"),
              switch("Programming", "  ".join(GROUPS["programming"]), "programming"),
              title="Keys to practise", description="Letters and simple punctuation are always included. Switch on "
              "the harder keys when you want them; they arrive one at a time.")
        group(page, switch("Two words at once", "Let hawkmoths bring pairs of words, with a space between",
                           "phrases"), title="Moth Watch")
        combo = Adw.ComboRow(title="Go to", model=Gtk.StringList.new(
            ["Where I am"] + [n for n, _ in STAGES]))

        def jump(w, _s):
            if w.get_selected():
                c.go_to(STAGES[w.get_selected() - 1][1])
                c.save()
                self.refresh()
        combo.connect("notify::selected", jump)
        reset = Adw.ButtonRow(title="Start All Over…")
        reset.add_css_class("destructive-action")

        def erase(_r):
            ask = Adw.AlertDialog(heading="Start all over?",
                                  body="This forgets your progress, tests and scores. Your name stays.")
            ask.add_response("no", "Cancel")
            ask.add_response("yes", "Start Over")
            ask.set_response_appearance("yes", Adw.ResponseAppearance.DESTRUCTIVE)

            def done(_d, answer):
                if answer == "yes":
                    c.reset()
                    c.save()
                    self.refresh()
                    dialog.close()
            ask.connect("response", done)
            ask.present(dialog)
        reset.connect("activated", erase)
        group(page, combo, reset, title="Course", description="Keys are added as you are ready for them, "
              "but you can go anywhere you like.")
        dialog.add(page)
        dialog.connect("closed", lambda _d: (c.prepare(), c.save()))
        dialog.present(self)

    def show_help(self):
        dialog = Adw.Dialog(title="Help", content_width=620, content_height=600)
        view = Adw.ToolbarView()
        view.add_top_bar(Adw.HeaderBar())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=6, margin_bottom=24,
                      margin_start=18, margin_end=18)
        for line in (HERE / "help.txt").read_text("utf-8").splitlines():
            if line.startswith("# "):
                box.append(Gtk.Label(label=line[2:], xalign=0, css_classes=["title-3"], margin_top=12))
            elif line:
                box.append(Gtk.Label(label=line, wrap=True, xalign=0))
        view.set_content(Gtk.ScrolledWindow(child=box, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True))
        dialog.set_child(view)
        dialog.present(self)


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.window = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        icons = HERE.parents[1] / "data" / "icons"      # only when run from the source tree
        if icons.is_dir():
            Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(str(icons))
        Gtk.Window.set_default_icon_name(APP_ID)
        for name, fn, keys in (("preferences", lambda: self.window.preferences(), ["<Ctrl>comma"]),
                               ("help", lambda: self.window.show_help(), ["F1"]),
                               ("about", self.about, []),
                               ("quit", lambda: self.window.close(), ["<Ctrl>q"])):
            a = Gio.SimpleAction(name=name)
            a.connect("activate", lambda _a, _p, f=fn: f())
            self.add_action(a)
            self.set_accels_for_action(f"app.{name}", keys)

    def do_activate(self):
        if self.window:
            self.window.present()
            return
        latest = students()
        self.window = Window(self, Course(latest[0]["path"] if latest else None))
        self.window.present()
        self.window.go.grab_focus()
        self.window.greet()

    def about(self):
        Adw.AboutDialog(application_name=NAME, application_icon=APP_ID, version=VERSION,
                        comments="A typing tutor that makes up its sentences as it goes, from the keys you know.",
                        license_type=Gtk.License.GPL_3_0).present(self.window)


def main():
    return App().run(sys.argv)
