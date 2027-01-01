"""The main window: home, lessons, tests, report, game and preferences."""
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Graphene, Gtk, Pango

from . import APP_ID, NAME, VERSION, courses, style
from .course import GROUPS, HANDS, HOME_ROW, STAGES, Course, percent, students, tidy_name, wpm
from .game import GamePage
from .pages import (HERE, ExercisePage, KeypadPage, LessonPage, OneKeyPage, PlacementPage, TestPage, key_name,
                    lesson_title, simpler, stories)
from .sound import Speaker
from .welcome import NewStudentPage, StudentsPage, after_painting
from .widgets import KeyboardChart, KeyGraph, KeyMap, MapLegend, TestGraph, ThemePreview, legend

WEBSITE = "https://github.com/fastrizwaan/TypingTutor"


def row(title, subtitle, action, icon="go-next-symbolic", note=None):
    r = Adw.ActionRow(title=GLib.markup_escape_text(title), subtitle=GLib.markup_escape_text(subtitle),
                      activatable=True)
    if note:
        r.add_suffix(note)
    r.add_suffix(Gtk.Image(icon_name=icon))
    r.connect("activated", lambda _r: action())
    return r


def group(page, *rows, title="", description=""):
    g = Adw.PreferencesGroup(title=title, description=description)
    for r in rows:
        g.add(r)
    page.add(g)
    return g


def tick():
    return Gtk.Image(icon_name="object-select-symbolic", tooltip_text="Finished")


def value_row(title):
    r, label = Adw.ActionRow(title=title), Gtk.Label(css_classes=["numeric"])
    r.add_suffix(label)
    return r, label


def boxed_list():
    return Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)


def side_row(title, icon):
    box = Gtk.Box(spacing=12)
    box.append(Gtk.Image(icon_name=icon))
    box.append(Gtk.Label(label=title, xalign=0))
    r = Gtk.ListBoxRow(child=box)
    r.update_property([Gtk.AccessibleProperty.LABEL], [title])
    return r


def move_by(widget):
    """Let a drag that starts anywhere on `widget` move its window. Text entries keep their own dragging."""
    if not widget or hasattr(widget, "moves_window"):
        return
    widget.moves_window = True

    def update(drag, dx, dy):
        _ok, x, y = drag.get_start_point()
        if not widget.drag_check_threshold(int(x), int(y), int(x + dx), int(y + dy)):
            return
        window = widget.get_native()
        _ok, at = widget.compute_point(window, Graphene.Point().init(x, y))
        drag.set_state(Gtk.EventSequenceState.CLAIMED)     # so that letting go does not press a button or row
        left, top = window.get_surface_transform()
        window.get_surface().begin_move(drag.get_device(), drag.get_current_button(), at.x + left, at.y + top,
                                        drag.get_current_event_time())
        drag.reset()
    drag = Gtk.GestureDrag()
    drag.connect("drag-update", update)
    widget.add_controller(drag)


class Window(Adw.ApplicationWindow):
    MORE = (("preferences", "Preferences", "preferences-system-symbolic"),
            ("help", "Help", "help-browser-symbolic"),
            ("about", "About", "help-about-symbolic"))

    def __init__(self, application, course):
        super().__init__(application=application, title=NAME, default_width=1000, default_height=700)
        self.add_css_class("main-window")
        self.course = course
        self.entered = False                       # until somebody says who they are, there is nothing to save
        self.previews = []
        style.apply(self._theme())
        style.watch(self._recolour)
        self.speaker = Speaker(lambda: self.course.sound, self.error_bell)
        self.nav = Adw.NavigationView()
        self.nav.connect("pushed", lambda _n: self.speaker.hush())
        self.toasts = Adw.ToastOverlay(child=self.nav)
        self.set_content(self.toasts)
        # The window can be moved by any part of it. The navigation view lets no press through to what is
        # around it, so it has to be watched itself; dialogs lie outside it.
        move_by(self.nav)
        self.connect("notify::visible-dialog", lambda *_a: move_by(self.get_visible_dialog()))
        self.set_size_request(360, 420)

        self.tabs = Adw.ViewStack()
        for name, label, icon, build in (
                ("home", "Welcome", "avatar-default-symbolic", self._home),
                ("lessons", "Course", "input-keyboard-symbolic", self._lessons),
                ("tests", "Tests", "document-edit-symbolic", self._tests),
                ("report", "Report", "view-list-symbolic", self._report),
                ("game", "Game", "input-gaming-symbolic", self._game)):
            self.tabs.add_titled_with_icon(build(), name, label, icon)
        for name, label, icon in self.MORE:        # only in the sidebar and the menu
            self.tabs.add_titled_with_icon(Adw.Bin(), name, label, icon).set_visible(False)
        self.extras = {"preferences": self._preferences, "help": self._help, "about": self._about}
        self.tab = "home"
        view = Adw.ToolbarView(content=self.tabs, css_classes=["content-panel", "beside"],
                               overflow=Gtk.Overflow.HIDDEN)
        header = Adw.HeaderBar(title_widget=Gtk.Box())
        self.heading = Gtk.Label(css_classes=["title-1", "page-title"], visible=False)     # the sidebar says it
        header.pack_start(self.heading)
        menu = Gio.Menu()
        menu.append("Change Student…", "app.students")
        for name, label, _icon in self.MORE:
            menu.append(label, f"app.{name}")
        more = Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True,
                              tooltip_text="Main Menu", visible=False)
        header.pack_end(more)
        view.add_top_bar(header)
        bar = self.bar = Adw.ViewSwitcherBar(stack=self.tabs)
        view.add_bottom_bar(bar)
        split = Adw.OverlaySplitView(content=view, sidebar=self._sidebar(), sidebar_position=Gtk.PackType.END,
                                     min_sidebar_width=190, max_sidebar_width=220, enable_show_gesture=False,
                                     enable_hide_gesture=False)
        self.view, self.split = view, split
        self.root = Adw.NavigationPage(child=split, title=NAME)
        self.nav.add(self.root)
        # with little room, the sidebar gives way to a bar at the bottom and a menu
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 760sp"))
        for widget, prop, value in ((split, "collapsed", True), (split, "show-sidebar", False),
                                    (bar, "reveal", True), (more, "visible", True),
                                    (self.heading, "visible", True), (self.top, "orientation", Gtk.Orientation.VERTICAL)):
            narrow.add_setter(widget, prop, value)
        narrow.connect("apply", lambda _b: (self.add_css_class("narrow"), self._arrange()))
        narrow.connect("unapply", lambda _b: (self.remove_css_class("narrow"), self._arrange()))
        self.add_breakpoint(narrow)
        self.tabs.connect("notify::visible-child-name", lambda *_a: self._tab_changed())
        self._tab_changed()
        self.refresh()
        self.connect("close-request", self._closing)

    def _sidebar(self):
        """The tabs, then preferences and the like, down the right side."""
        self.side = Gtk.ListBox(css_classes=["side-list"], selection_mode=Gtk.SelectionMode.BROWSE)
        self.side.update_property([Gtk.AccessibleProperty.LABEL], ["Sections"])
        self.side_rows = {}
        for page in self.tabs.get_pages():
            r = self.side_rows[page.get_name()] = side_row(page.get_title(), page.get_icon_name())
            r.name = page.get_name()
            self.side.append(r)
        self.side.connect("row-selected", lambda _l, r: r and self.tabs.set_visible_child_name(r.name))
        # pressing Course always leads to one's own course, also from a lesson or the choice of courses
        self.side.connect("row-activated", lambda _l, r: r.name == "lessons" and self.show_study("course"))
        self.side_rows[self.MORE[0][0]].add_css_class("apart")
        brand = Gtk.Box(spacing=10, margin_start=14, margin_end=14, margin_top=12, margin_bottom=18)
        brand.append(Gtk.Image(icon_name=APP_ID, pixel_size=32))
        brand.append(Gtk.Label(label=NAME, css_classes=["brand"]))
        side = Adw.ToolbarView(css_classes=["side"], content=Gtk.ScrolledWindow(child=self.side, hscrollbar_policy=Gtk.PolicyType.NEVER))
        # above the tabs: the student's picture, with a menu to change to another
        self.me_avatar = Adw.Avatar(size=28, show_initials=True)
        me = Gtk.Box(spacing=6)
        me.append(self.me_avatar)
        me.append(Gtk.Image(icon_name="pan-down-symbolic"))
        self.me = Gtk.MenuButton(child=me, css_classes=["flat", "me"], valign=Gtk.Align.CENTER)
        self.me.set_create_popup_func(lambda b: b.set_menu_model(self._student_menu()))
        header = Adw.HeaderBar(title_widget=Gtk.Box())
        header.pack_start(self.me)
        side.add_top_bar(header)
        side.add_bottom_bar(brand)
        return side

    def _theme(self):
        """The student's theme; until somebody says who they are, the system's."""
        return self.course.theme if self.entered else "system"

    def _recolour(self):
        """The desktop has turned dark or light, or changed its accent colour."""
        self._arrange()

        def redraw(w):                             # some widgets paint themselves
            w.queue_draw()
            child = w.get_first_child()
            while child:
                redraw(child)
                child = child.get_next_sibling()
        redraw(self)

    def _student_menu(self):
        """The others who were here lately, somebody new, and the page with everybody."""
        menu, others, more = Gio.Menu(), Gio.Menu(), Gio.Menu()
        for s in [s for s in students() if s["path"] != self.course.path][:6]:
            item = Gio.MenuItem.new((s["name"] or "No name").replace("_", "__"), None)
            item.set_action_and_target_value("app.switch-student", GLib.Variant("s", str(s["path"])))
            others.append_item(item)
        more.append("New Student…", "app.new-student")
        more.append("All Students…", "app.students")
        menu.append_section("Change to", others) if others.get_n_items() else None
        menu.append_section(None, more)
        return menu

    def _arrange(self):
        """Lay the window out as the student likes it."""
        c = self.course
        for name, on in (("flush", c.flush), ("left", c.sidebar_left),
                         ("deep", c.deep and not style.current["dark"])):   # dark pages are the darker part already
            (self.add_css_class if on else self.remove_css_class)(name)
        self.split.set_sidebar_position(Gtk.PackType.START if c.sidebar_left else Gtk.PackType.END)
        # beside the sidebar the header is empty, unless the desktop has window buttons on the page's side
        start, _colon, end = (self.get_settings().get_property("gtk-decoration-layout") or "").partition(":")
        header = self.has_css_class("narrow") or any(b in (end if c.sidebar_left else start)
                                                     for b in ("close", "minimize", "maximize"))
        self.view.set_reveal_top_bars(header)
        (self.remove_css_class if header else self.add_css_class)("bare")
        for p in self.previews:
            p.set_layout(c.flush, c.sidebar_left)
        KeyboardChart.swap(c.swap_light, c.swap_dark)
        KeyboardChart.show_hands(c.hands, c.moving)

    def _tab_changed(self):
        name = self.tabs.get_visible_child_name()
        if self.tab == "preferences" != name:
            self._settle()
        if self.tab == "lessons" != name:
            self.place = ("course",)
            self._show_study()
        self.tab = name
        if name in self.extras:                    # made afresh, to show things as they are now
            self.tabs.get_visible_child().set_child(self.extras[name]())
        elif name == "home" and self.entered:
            self.home.set_child(self.overview)
        self.side.select_row(self.side_rows[name])
        self.heading.set_label(self.tabs.get_page(self.tabs.get_visible_child()).get_title())

    def _settle(self):
        """Put changed preferences to use and keep them."""
        self.course.prepare()
        self.course.save()

    def show_extra(self, name):
        """Preferences, help or about: a tab, or a dialog on top of a lesson so as not to end it."""
        if self.nav.get_visible_page() is self.root:
            self.tabs.set_visible_child_name(name)
            return
        if self.get_visible_dialog():
            return
        dialog = Adw.Dialog(title=self.tabs.get_page(self.tabs.get_child_by_name(name)).get_title(),
                            content_width=620, content_height=600)
        view = Adw.ToolbarView(content=self.extras[name]())
        view.add_top_bar(Adw.HeaderBar())
        dialog.set_child(view)
        if name == "preferences":
            dialog.connect("closed", lambda _d: self._settle())
        dialog.present(self)

    def _closing(self, _w):
        self.speaker.close()
        if self.entered:
            self.course.save()

    # -- students -------------------------------------------------------------
    def ask_who(self):
        """The first thing seen, and where to change to another student."""
        self._unlock()
        self.tabs.set_visible_child_name("home")
        self.home.set_child(StudentsPage(self) if students() else NewStudentPage(self))
        self.home.get_child().ask()

    def ask_name(self):
        """The same page, for somebody new."""
        back = self.ask_who if isinstance(self.home.get_child(), StudentsPage) else self.show_overview
        self.tabs.set_visible_child_name("home")
        page = NewStudentPage(self, back)
        self.home.set_child(page)
        page.ask()

    def show_overview(self):
        """The Welcome page of the student who is here."""
        self.tabs.set_visible_child_name("home")
        self.home.set_child(self.overview)
        after_painting(self.go, self.go.grab_focus)

    def _unlock(self):
        """Until somebody says who they are, only what belongs to nobody can be opened."""
        for name, r in self.side_rows.items():
            r.set_sensitive(self.entered or name in ("home", "help", "about"))
            if name != "home" and name not in self.extras:            # in the bar at the bottom
                self.tabs.get_page(self.tabs.get_child_by_name(name)).set_visible(self.entered)
        self.me.set_visible(self.entered)
        self.bar.set_stack(None)                   # it only counts the pages, to see if it is needed, when given them
        self.bar.set_stack(self.tabs)
        self.get_application().lookup_action("preferences").set_enabled(self.entered)

    def _blank(self):
        """A course for someone new, which looks as the window does now."""
        c, old = Course(), self.course
        c.theme, c.flush, c.sidebar_left, c.deep = self._theme(), old.flush, old.sidebar_left, old.deep
        c.swap_light, c.swap_dark = old.swap_light, old.swap_dark
        c.hands, c.moving = old.hands, old.moving
        return c

    def add_student(self, name):
        c = self._blank()
        c.name = name
        self._enter(c)

    def switch_to(self, path):
        self._enter(self.course if path == self.course.path else Course(path))

    def _enter(self, course):
        """Begin with this student, showing how far they are."""
        if course is not self.course:
            if self.entered:
                self.course.save()
            self.speaker.stop()
            self.course = course
        self.entered = True
        course.save()                              # now the latest, so first next time
        self.place = ("course",)
        self._unlock()
        self.refresh()
        self.show_overview()

    def remove_student(self, s, then):
        ask = Adw.AlertDialog(heading=f"Remove {s['name'] or 'this student'}?",
                              body="Everything saved for them will be deleted.")
        ask.add_response("no", "Cancel")
        ask.add_response("yes", "Remove")
        ask.set_response_appearance("yes", Adw.ResponseAppearance.DESTRUCTIVE)

        def done(_d, answer):
            if answer == "yes":
                s["path"].unlink(missing_ok=True)
                if s["path"] == self.course.path:          # or closing the window would bring them back
                    self.course, self.entered = self._blank(), False
                    self._unlock()
                    self.refresh()
                then()
        ask.connect("response", done)
        ask.present(self)

    # -- tabs -----------------------------------------------------------------
    def _home(self):
        """The overview of a student or, before there is one, the question who it is: see ask_who()."""
        page = self.overview = Adw.PreferencesPage()
        self.avatar = Adw.Avatar(size=64, show_initials=True)
        self.name_label = Gtk.Label(css_classes=["title-1"], xalign=0, hexpand=True, wrap=True,
                                    wrap_mode=Pango.WrapMode.WORD_CHAR)
        self.next_label = Gtk.Label(css_classes=["dim-label"], xalign=0, wrap=True)
        names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
        names.append(self.name_label)
        names.append(self.next_label)
        self.go = Gtk.Button(valign=Gtk.Align.CENTER, css_classes=["pill", "suggested-action"])
        self.go.connect("clicked", lambda _b: self.open_next())
        who = Gtk.Box(spacing=18)
        who.append(self.avatar)
        who.append(names)
        self.top = Gtk.Box(spacing=18)             # with little room, the button goes below the name
        self.top.append(who)
        self.top.append(self.go)
        group(page, self.top)

        def study(*place):
            self.tabs.set_visible_child_name("lessons")
            self.show_study(*place)

        def progress_row(action):
            r, bar = Adw.ActionRow(activatable=True), Gtk.LevelBar(valign=Gtk.Align.CENTER, width_request=160)
            r.add_suffix(bar)
            r.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            r.connect("activated", lambda _r: action())
            return r, bar
        self.course_row, self.course_bar = progress_row(lambda: study("course"))
        self.now_row, self.now_bar = progress_row(lambda: study("lesson", self.now))
        self.other_row = row("Choose a course", "", lambda: study("choose"))
        group(page, self.course_row, self.now_row, self.other_row, title="Your course")
        self.level_row = Adw.ActionRow(title="Keys you know", activatable=True, tooltip_text="See them on the keyboard")
        self.level_row.connect("activated", lambda _r: study("pace"))
        self.level_bar = Gtk.LevelBar(valign=Gtk.Align.CENTER, width_request=160)
        self.level_row.add_suffix(self.level_bar)
        self.level_row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.home_rows = {n: value_row(n) for n in ("Speed", "Accuracy", "Latest test", "Best Letter Invasion")}
        group(page, self.level_row, *(r for r, _l in self.home_rows.values()), title="How it is going")
        self.home = Adw.Bin()
        return self.home

    def _lessons(self):
        """The choice of courses, the lessons of one, or the exercises of a lesson: see show_study()."""
        self.place, self.study_focus = ("course",), None
        self.pace_page, self.study = self._pace(), Adw.Bin(css_classes=["paged"], vexpand=True)
        self.trail = Gtk.Box(spacing=2)
        self.trail_view = Adw.Clamp(child=self.trail, maximum_size=600, margin_start=12, margin_end=12,
                                    css_classes=["trail"])
        both = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        both.append(self.trail_view)
        both.append(self.study)
        keys = Gtk.ShortcutController()
        for key in ("Escape", "<Alt>Left"):
            keys.add_shortcut(Gtk.Shortcut.new(Gtk.ShortcutTrigger.parse_string(key),
                                               Gtk.CallbackAction.new(lambda *_a: self._up())))
        both.add_controller(keys)
        return both

    def _show_trail(self, what, info, lesson=None):
        """Above the page, where it is, as in Courses › Touch Typing › Lesson 2, and a button to go back."""
        while child := self.trail.get_first_child():
            self.trail.remove(child)
        way = [("Courses", ("choose",))]
        if what == "pace":
            way.append((courses.PACE.title, ("pace",)))
        elif what != "choose":
            way.append((info.title, ("course",)))
        if lesson:
            way.append((f"Lesson {info.lessons.index(lesson) + 1}", ("lesson", lesson)))
        self.up = way[-2][1] if len(way) > 1 else None
        self.trail_view.set_visible(bool(self.up))
        if not self.up:
            return
        back = Gtk.Button(child=Adw.ButtonContent(icon_name="go-previous-symbolic", label="Back"), margin_end=8)
        back.connect("clicked", lambda _b: self._up())
        self.trail.append(back)
        for label, place in way[:-1]:
            b = Gtk.Button(label=label, css_classes=["flat"])
            b.connect("clicked", lambda _b, place=place: self.show_study(*place))
            self.trail.append(b)
            self.trail.append(Gtk.Label(label="›", css_classes=["dim-label"]))
        self.trail.append(Gtk.Label(label=way[-1][0], css_classes=["heading"], margin_start=8,
                                    ellipsize=Pango.EllipsizeMode.END))

    def _up(self):
        """One step back towards the courses."""
        if not self.up:
            return False
        self.show_study(*self.up)
        return True

    def show_study(self, *place):
        """("choose",), ("course",), ("lesson", lesson) or ("pace",)."""
        self.place = place
        self._show_study()
        self._focus_study()

    def _focus_study(self):
        if self.study_focus:
            self.study_focus.grab_focus()

    def _show_study(self):
        info = courses.COURSES.get(self.course.course_id)
        what, *more = self.place
        if what == "lesson" and (not info or more[0] not in info.lessons):
            what, more = "course", []
        if what == "course" and not info:
            what = "choose"
        if what == "course" and info is courses.PACE:
            what = "pace"
        if what == "pace":
            self.study_focus = self.pace_go
            page = self.pace_page
        else:
            page = {"choose": self._choice, "course": self._course, "lesson": self._exercises}[what](*more)
        self._show_trail(what, info, *more)
        if self.study.get_child() is not page:
            self.study.set_child(page)

    def _study_head(self, title, text, *buttons):
        """A heading with buttons below it; the first button is the one to press."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.append(Gtk.Label(label=title, css_classes=["title-2"], xalign=0, wrap=True))
        if text:
            box.append(Gtk.Label(label=text, css_classes=["dim-label"], xalign=0, wrap=True))
        line = Gtk.Box(spacing=12, margin_top=10)
        for i, (label, action) in enumerate(buttons):
            b = Gtk.Button(label=label, css_classes=["pill"] + ["suggested-action"] * (i == 0))
            b.connect("clicked", lambda _b, f=action: f())
            line.append(b)
        box.append(line)
        return box, line.get_first_child()

    def _choice(self):
        """Every course, one of them open."""
        page, chosen = Adw.PreferencesPage(), courses.COURSES.get(self.course.course_id)
        self.study_focus = None
        g, rows = Adw.PreferencesGroup(title="Choose a course", description="You can change to another whenever you "
                                       "like. Each remembers how far you are."), []

        def opened(r, _p):
            if r.get_expanded():
                for other in rows:
                    if other is not r:
                        other.set_expanded(False)
        for title, some in ((courses.TOUCH.title, [courses.TOUCH]), (courses.SPEED.title, [courses.SPEED]),
                            ("Extra Courses", courses.EXTRAS), (courses.PACE.title, [courses.PACE])):
            r = Adw.ExpanderRow(title=title, subtitle="Numbers, special marks, number pad and stories"
                                if len(some) > 1 else self._how_far(some[0]))
            here = chosen in some if chosen else some[0] is courses.TOUCH
            inside, go = self._course_card(some, chosen)
            r.add_row(Gtk.ListBoxRow(child=inside, activatable=False, focusable=False))
            if here:
                self.study_focus = go
                if chosen:
                    r.add_suffix(Gtk.Label(label="Your course", css_classes=["accent", "caption-heading"]))
            r.set_expanded(here)
            r.connect("notify::expanded", opened)
            rows.append(r)
            g.add(r)
        page.add(g)
        if not self.course.started:
            group(page, row("I type already", "Copy a short text, and we will find where you should begin",
                            lambda: self.nav.push(PlacementPage(self))))
        return page

    def _how_far(self, info):
        if info is courses.PACE:
            c = self.course
            return f"{len(c.known())} of {len(c.wanted())} keys met"
        done, total = courses.progress(self.course, info)
        return "Finished" if done == total else f"{done} of {total} lessons finished" \
            if courses.begun(self.course, info) else f"{total} lessons, not started"

    def _course_card(self, some, chosen):
        """What is inside a course's row, and its button. Several courses share one row, with a list to pick from."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=14, margin_bottom=14,
                      margin_start=14, margin_end=14)
        about = Gtk.Label(wrap=True, xalign=0)
        far = Gtk.Label(css_classes=["dim-label"], xalign=0, hexpand=True, wrap=True)
        go = Gtk.Button(css_classes=["pill", "suggested-action"])
        pick = Gtk.DropDown.new_from_strings([i.title for i in some])
        pick.update_property([Gtk.AccessibleProperty.LABEL], ["Course"])
        pick.set_visible(len(some) > 1)
        pick.set_selected(some.index(chosen) if chosen in some else 0)

        def show(*_a):
            info = some[pick.get_selected()]
            about.set_label(info.about)
            far.set_label(self._how_far(info) if len(some) > 1 else "")
            go.set_label("Back to This Course" if info is chosen else "Open This Course")

        def start(_b):
            self.course.course_id = some[pick.get_selected()].id
            self.course.save()
            self.place = ("course",)
            self.refresh()
            self._focus_study()
        pick.connect("notify::selected", show)
        go.connect("clicked", start)
        show()
        line = Gtk.Box(spacing=12)
        line.append(far)
        line.append(go)
        for w in (pick, about, line):
            box.append(w)
        return box, go

    def _course(self):
        """The lessons of the chosen course."""
        c = self.course
        page, info = Adw.PreferencesPage(), courses.COURSES[c.course_id]
        todo = courses.next_exercise(c, info)
        change = ("Change Course", lambda: self.show_study("choose"))
        head, self.study_focus = self._study_head(
            info.title, self._next_words() if todo else "You have finished this course. Any lesson can be done again.",
            *([("Continue" if courses.begun(c, info) else "Start Now", self.open_next)] if todo else []), change)
        done, total = courses.progress(c, info)
        bar = Gtk.LevelBar(max_value=total, value=done, margin_top=12, tooltip_text=self._how_far(info))
        bar.update_property([Gtk.AccessibleProperty.LABEL], ["Lessons finished"])
        head.append(bar)
        group(page, head)
        lessons = boxed_list()
        for n, x in enumerate(info.lessons, 1):
            ticks, finished = sum(courses.step_done(c, info, x, s) for s in x.steps), courses.lesson_done(c, info, x)
            here = Gtk.Label(label="You are here", css_classes=["accent", "caption-heading"]) \
                if todo and x is todo[0] else None
            r = row(lesson_title(info, x), f"{ticks} of {len(x.steps)} exercises" if ticks and not finished else "",
                    lambda x=x: self.show_study("lesson", x), note=tick() if finished else here)
            r.add_prefix(Gtk.Label(label=str(n), css_classes=["numeric", "dim-label"], width_chars=2, xalign=1))
            lessons.append(r)
        group(page, lessons, title="Lessons")
        return page

    def _exercises(self, lesson):
        """The exercises of one lesson."""
        c, page = self.course, Adw.PreferencesPage()
        info = courses.COURSES[c.course_id]
        n = info.lessons.index(lesson)
        left = [s for s in lesson.steps if not courses.step_done(c, info, lesson, s)]
        go = "Start" if len(left) == len(lesson.steps) else "Continue", \
            lambda: self.open_exercise(info, lesson, (left or lesson.steps)[0])
        if not left:
            go = ("Next Lesson", lambda: self.show_study("lesson", info.lessons[n + 1])) \
                if n + 1 < len(info.lessons) else ("Start Again", go[1])
        head, self.study_focus = self._study_head(
            f"Lesson {n + 1}: {lesson_title(info, lesson)}", info.title,
            go)
        group(page, head)
        steps = boxed_list()
        for i, s in enumerate(lesson.steps, 1):
            r = row(courses.STEPS[s], "", lambda s=s: self.open_exercise(info, lesson, s), "media-playback-start-symbolic",
                    None if s in left else tick())
            r.add_prefix(Gtk.Label(label=f"{n + 1}.{i}", css_classes=["numeric", "dim-label"]))
            steps.append(r)
        group(page, steps, title="Exercises", description="You know these keys already, so this lesson is optional"
              if left and courses.lesson_done(c, info, lesson) else "")
        beside = boxed_list()
        for label, at, icon in (("Next lesson", n + 1, "go-next-symbolic"), ("Previous lesson", n - 1, "go-previous-symbolic")):
            if 0 <= at < len(info.lessons):
                x = info.lessons[at]
                beside.append(row(f"{label}: {lesson_title(info, x)}", "", lambda x=x: self.show_study("lesson", x), icon))
        group(page, beside)
        return page

    def _pace(self):
        """Lessons that follow the student instead of a list."""
        page = Adw.PreferencesPage()
        head, self.pace_go = self._study_head(courses.PACE.title, "", ("Next Lesson", self.open_lesson))
        group(page, head)
        self.lesson_row = row("Lesson", "", self.open_lesson)
        group(page, self.lesson_row,
              row("One key", "A little extra help with a key you choose", self.choose_key),
              row("Number pad", "Figures with your right hand", lambda: self.nav.push(KeypadPage(self))),
              title="Lessons")
        self.key_map, self.map_legend = KeyMap(self.open_key), MapLegend()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.append(self.key_map)
        box.append(self.map_legend)
        group(page, box, title="Your keys", description="Choose a key to practise it")
        self.stage_list = boxed_list()
        group(page, self.stage_list, title="The course")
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
        self.test_graph = TestGraph()
        box = Gtk.Box(css_classes=["card"])
        box.append(self.test_graph)
        self.trend = group(page, box, title="Speed in tests", description="Number pad tests are left out")
        self.test_list = boxed_list()
        group(page, self.test_list, title="Tests")
        return page

    def _game(self):
        page = Adw.PreferencesPage()
        group(page, row("Letter Invasion", "Send the runaway words back before they land",
                        lambda: self.nav.push(GamePage(self)), "media-playback-start-symbolic"), title="Game")
        self.score_list = boxed_list()
        group(page, self.score_list, title="High scores")
        return page

    def refresh(self):
        c, known = self.course, self.course.known()
        style.apply(self._theme())
        self._arrange()
        self.avatar.set_text(c.name)
        self.me_avatar.set_text(c.name)
        about = f"{c.name or 'No name'}: change student"
        self.me.set_tooltip_text(about)
        self.me.update_property([Gtk.AccessibleProperty.LABEL], [about])
        self.name_label.set_text(c.name or "Hello")
        self.go.set_label("Continue" if c.course_id else "Choose a Course")
        self.next_label.set_text(self._next_words())
        self.lesson_row.set_subtitle(GLib.markup_escape_text(
            self._pace_words() if c.started else "Freshly invented sentences, using the keys you know"))
        self.key_map.show_course(c, key_name, lambda k: f"{wpm(1, c.key(k).ms)} WPM" if c.key(k).presses else "")
        self.map_legend.show_course(c)
        self._show_stages()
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
                ("Best Letter Invasion", str(best["score"]) if best else "–",
                 f"Round {best.get('round', best.get('night', 1))}, {best['date']}" if best else "")):
            r, label = self.home_rows[name]
            label.set_text(value)
            r.set_visible(value != "–")            # a new student has nothing to see here
            r.set_subtitle(GLib.markup_escape_text(note))
        for name, value in (("Speed", speed), ("Accuracy", right),
                            ("Keys at your goal", f"{c.at_goal()} of {len(known)}")):
            self.report_rows[name][1].set_text(value)
        self._show_course()
        self._show_study()
        self._show_tests()
        self._show_scores()

    def _show_course(self):
        """On the Welcome page: the chosen course, the lesson the student is at, and the other courses begun."""
        c, info = self.course, courses.COURSES.get(self.course.course_id)
        self.course_row.set_visible(bool(info))
        todo = info and courses.next_exercise(c, info)
        self.now_row.set_visible(bool(todo))
        if info:
            self.course_row.set_title(GLib.markup_escape_text(info.title))
            self.course_row.set_subtitle(self._how_far(info))
            done, total = courses.progress(c, info)
            self.course_bar.set_visible(total > 0)     # at one's own pace, "Keys you know" says it
            self.course_bar.set_max_value(total or 1)
            self.course_bar.set_value(done)
        if todo:
            self.now = lesson = todo[0]
            done = sum(courses.step_done(c, info, lesson, s) for s in lesson.steps)
            self.now_row.set_title(GLib.markup_escape_text(
                f"Lesson {info.lessons.index(lesson) + 1}, {lesson_title(info, lesson)}"))
            self.now_row.set_subtitle(f"{done} of {len(lesson.steps)} exercises finished")
            self.now_bar.set_max_value(len(lesson.steps))
            self.now_bar.set_value(done)
        others = [i.title for i in courses.COURSES.values() if i is not info and c.finished.get(i.id)]
        self.other_row.set_title("Change course" if info else "Choose a course")
        self.other_row.set_subtitle(GLib.markup_escape_text(
            f"Also begun: {', '.join(others)}" if others else "Touch typing, speed, numbers, stories and more"))

    def _next_words(self):
        """What comes next in the chosen course."""
        info = courses.COURSES.get(self.course.course_id)
        if not info:
            return "Choose a course to begin"
        if info is courses.PACE:
            return self._pace_words()
        todo = courses.next_exercise(self.course, info)
        if not todo:
            return f"{info.title} is finished. How about another course?"
        return f"Next: lesson {info.lessons.index(todo[0]) + 1}, {lesson_title(info, todo[0])} · {courses.STEPS[todo[1]]}"

    def _pace_words(self):
        """What the next lesson at one's own pace is for."""
        what, keys = self.course.next_step()
        *others, last = [key_name(k) if k.isalnum() else f"‘{k}’" for k in keys or " "]
        listed = f"{', '.join(others)} and {last}" if others else last
        return {"new": f"Next: a new key, {listed}", "shift": "Next: capital letters",
                "practise": f"Next: practise {listed}",
                "done": "Every key is settled. How about a test?"}[what]

    def _show_stages(self):
        self.stage_list.remove_all()
        here = True                                # the first unfinished stage is where the student is
        for name, met, total in self.course.stages():
            r = Adw.ActionRow(title=name, subtitle=f"{met} of {total} keys")
            if met == total:
                r.add_suffix(Gtk.Image(icon_name="object-select-symbolic", tooltip_text="Done"))
            elif here:
                r.add_suffix(Gtk.Label(label="You are here", css_classes=["accent", "caption-heading"]))
                here = False
            self.stage_list.append(r)

    def _show_tests(self):
        self.test_list.remove_all()
        speeds = [t for t in self.course.tests if t["kind"] != "Keypad"][-30:]
        self.trend.set_visible(len(speeds) > 1)
        self.test_graph.set_tests(speeds, self.course.goal)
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
                " · ".join(filter(None, (name, f"round {s.get('round', s.get('night', 1))}", s["date"]))))))
        if not table:
            self.score_list.append(Adw.ActionRow(title="No scores yet"))

    # -- doing things ---------------------------------------------------------
    def open_next(self):
        """The next exercise of the chosen course, or the choice of courses if there is none."""
        info = courses.COURSES.get(self.course.course_id)
        todo = info and courses.next_exercise(self.course, info)
        if info is courses.PACE:
            self.open_lesson()
        elif todo:
            self.open_exercise(info, *todo)
        else:
            self.tabs.set_visible_child_name("lessons")
            self.show_study("choose")

    def open_exercise(self, info, lesson, step):
        self.tabs.set_visible_child_name("lessons")          # so that one always comes back to the lesson
        self.nav.push(ExercisePage(self, info, lesson, step))

    def open_lesson(self):
        self.course.started = True
        self.nav.push(LessonPage(self))

    def open_key(self, key):
        self.nav.push(OneKeyPage(self, key))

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
            b.connect("clicked", lambda _b, k=c: (dialog.close(), self.open_key(k)))
            flow.append(b)
        view.set_content(flow)
        dialog.set_child(view)
        dialog.present(self)

    def _themes(self):
        """A row of small pictures to choose a theme from."""
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=len(style.THEMES),
                           min_children_per_line=2, homogeneous=True, column_spacing=6, row_spacing=6)
        first, self.previews = None, []
        for name, theme in style.THEMES.items():
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            # the system's may be either, so half of each
            self.previews.append(ThemePreview(*(map(style.THEMES.get, ("gnome-light", "gnome-dark"))
                                                if name == "system" else (theme,))))
            self.previews[-1].set_layout(self.course.flush, self.course.sidebar_left)
            box.append(self.previews[-1])
            box.append(Gtk.Label(label=theme["name"], css_classes=["caption"]))
            b = Gtk.ToggleButton(child=box, group=first, active=name == style.known(self.course.theme),
                                 css_classes=["flat", "theme"], halign=Gtk.Align.CENTER)
            b.update_property([Gtk.AccessibleProperty.LABEL], [theme["name"]])
            first = first or b

            def chosen(b, name=name):
                if b.get_active():
                    self.course.theme = name
                    self.refresh()
            b.connect("toggled", chosen)
            flow.append(b)
        return flow

    def _preferences(self):
        """Two pages, with a switcher above them."""
        c = self.course
        page, looks = Adw.PreferencesPage(), Adw.PreferencesPage()
        stack = Gtk.Stack(css_classes=["paged"], vexpand=True, transition_type=Gtk.StackTransitionType.CROSSFADE)
        switcher, first = Gtk.Box(halign=Gtk.Align.CENTER, css_classes=["linked", "pages"]), None
        for child, label in ((page, "Practice"), (looks, "Appearance")):
            stack.add_child(child)
            b = Gtk.ToggleButton(label=label, group=first, active=not first, width_request=130)
            b.connect("toggled", lambda b, child=child: b.get_active() and stack.set_visible_child(child))
            switcher.append(b)
            first = first or b
        both = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        both.append(switcher)
        both.append(stack)
        entry = Adw.EntryRow(title="Name", text=c.name, show_apply_button=True)

        def rename(_e):
            name = tidy_name(entry.get_text(), c.path)
            if name:
                c.name = name
                c.save()
                self.refresh()
            else:
                self.toasts.add_toast(Adw.Toast(title="Somebody here already goes by that name" if name is None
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
        group(looks, self._themes(), title="Theme")
        group(looks, switch("Page to the edges", "With a line beside the sidebar, instead of a rounded page in a frame",
                           "flush"),
              switch("Sidebar on the left", "", "sidebar_left"),
              switch("Sidebar colour in lessons", "A darker background for lessons, tests and the game, in light themes",
                     "deep"), title="Layout")
        shown = Adw.ComboRow(title="Show hands", subtitle="On the home row, with the finger for each key",
                             model=Gtk.StringList.new(["With new keys", "Always", "Never"]), selected=HANDS.index(c.hands))
        moving = switch("Move the fingers", "They show how to reach each key and press it", "moving")
        moving.set_sensitive(c.hands != "never")

        def show(w, _s):
            c.hands = HANDS[w.get_selected()]
            moving.set_sensitive(c.hands != "never")
            self.refresh()
        shown.connect("notify::selected", show)
        sample = KeyboardChart()
        sample.set_margin_top(12)
        sample.show_key("J")
        group(looks, shown, moving,
              switch("Swap colours in light themes", "White keys on a coloured board", "swap_light"),
              switch("Swap colours in dark themes", "Paler keys on a darker board", "swap_dark"),
              sample, title="Lesson keyboard")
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
                    dialog = self.get_visible_dialog()
                    if self.nav.get_visible_page() is self.root:
                        self._tab_changed()        # show the preferences as they are now
                    elif dialog:
                        dialog.close()
            ask.connect("response", done)
            ask.present(self)
        reset.connect("activated", erase)
        group(page, combo, reset, title="Course", description="Keys are added as you are ready for them, "
              "but you can go anywhere you like.")
        return both

    def _help(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=24, margin_bottom=24,
                      margin_start=18, margin_end=18)
        for line in (HERE / "help.txt").read_text("utf-8").splitlines():
            if line.startswith("# "):
                box.append(Gtk.Label(label=line[2:], xalign=0, css_classes=["title-3"], margin_top=12))
            elif line:
                box.append(Gtk.Label(label=line, wrap=True, xalign=0))
        return Gtk.ScrolledWindow(child=Adw.Clamp(child=box, maximum_size=640),
                                  hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)

    def _about(self):
        page = Adw.PreferencesPage()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.append(Gtk.Image(icon_name=APP_ID, pixel_size=112))
        for text, look in ((NAME, "title-1"), (f"Version {VERSION}", "dim-label"),
                           ("A typing tutor that makes up its sentences as it goes, from the keys you know.", "body")):
            box.append(Gtk.Label(label=text, css_classes=[look], wrap=True, justify=Gtk.Justification.CENTER))
        group(page, box)

        def link(title, subtitle, uri):
            return row(title, subtitle, lambda: Gtk.UriLauncher(uri=uri).launch(self, None, None),
                       "adw-external-link-symbolic")
        group(page, link("Website", "Source code and instructions", WEBSITE),
              link("Report a problem", "Or suggest something", f"{WEBSITE}/issues"),
              link("Licence", "GNU General Public License, version 3 or later",
                   "https://www.gnu.org/licenses/gpl-3.0.html"))
        return page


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
        for name, fn, keys in (("students", lambda: self.window.ask_who(), []),
                               ("new-student", lambda: self.window.ask_name(), []),
                               ("preferences", lambda: self.window.show_extra("preferences"), ["<Ctrl>comma"]),
                               ("help", lambda: self.window.show_extra("help"), ["F1"]),
                               ("about", lambda: self.window.show_extra("about"), []),
                               ("quit", lambda: self.window.close(), ["<Ctrl>q"])):
            a = Gio.SimpleAction(name=name)
            a.connect("activate", lambda _a, _p, f=fn: f())
            self.add_action(a)
            self.set_accels_for_action(f"app.{name}", keys)
        a = Gio.SimpleAction(name="switch-student", parameter_type=GLib.VariantType("s"))
        a.connect("activate", lambda _a, path: self.window.switch_to(Path(path.get_string())))
        self.add_action(a)

    def do_activate(self):
        if self.window:
            self.window.present()
            return
        latest = students()
        self.window = Window(self, Course(latest[0]["path"] if latest else None))
        self.window.ask_who()
        self.window.present()


def main():
    return App().run(sys.argv)
