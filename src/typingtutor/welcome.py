"""Who is typing? The pages shown on starting, before the window itself."""
import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

from . import APP_ID, NAME
from .course import students, tidy_name


class StartPage(Adw.NavigationPage):
    """A panel in the middle of the window, with the app's name above it."""

    def __init__(self, app, heading, text):
        super().__init__(title=heading, can_pop=False)
        self.app = app
        brand = Gtk.Box(spacing=14, halign=Gtk.Align.CENTER, css_classes=["brand"])
        brand.append(Gtk.Image(icon_name=APP_ID, pixel_size=64))
        brand.append(Gtk.Label(label=NAME, css_classes=["title-1"]))
        self.panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, css_classes=["content-panel", "start"])
        for label, look in ((heading, "title-2"), (text, "body")):
            self.panel.append(Gtk.Label(label=label, xalign=0, wrap=True, css_classes=[look]))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24, valign=Gtk.Align.CENTER, margin_top=6,
                      margin_bottom=24, margin_start=12, margin_end=12)
        box.append(brand)
        box.append(self.panel)
        view = Adw.ToolbarView(css_classes=["side"], content=Gtk.ScrolledWindow(
            child=Adw.Clamp(child=box, maximum_size=520), hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True))
        view.add_top_bar(Adw.HeaderBar(show_title=False, show_back_button=False))
        self.set_child(view)
        self.connect("map", lambda _p: GLib.idle_add(self.begin))

    def begin(self):
        """Put the keyboard where it is wanted."""

    def button(self, label, action, *looks):
        b = Gtk.Button(label=label, use_underline=True, css_classes=["pill", *looks])
        b.connect("clicked", lambda _b: action())
        return b


class NewStudentPage(StartPage):
    def __init__(self, app, can_cancel):
        super().__init__(app, "Welcome, New User!", "What should we call you? Lessons, tests and scores are kept "
                                                    "separately for each person.")
        self.entry = Adw.EntryRow(title="Your name", max_length=40)
        box = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        box.append(self.entry)
        self.taken = Gtk.Label(label="Somebody here already goes by that name.", css_classes=["error"], wrap=True,
                               xalign=0, visible=False)
        self.go = self.button("_Continue", self.enter, "suggested-action")
        buttons = Gtk.Box(spacing=12, halign=Gtk.Align.END)
        if can_cancel:
            buttons.append(self.button("C_ancel", lambda: app.nav.pop()))
            self.set_can_pop(True)                 # so that Escape works too
        buttons.append(self.go)
        for w in (box, self.taken, buttons):
            self.panel.append(w)
        self.entry.connect("changed", lambda _e: self.changed())
        self.entry.connect("entry-activated", lambda _e: self.enter())
        self.changed()

    def begin(self):
        self.entry.grab_focus()

    def changed(self):
        name = tidy_name(self.entry.get_text())
        self.taken.set_visible(name is None)
        self.go.set_sensitive(bool(name))

    def enter(self):
        name = tidy_name(self.entry.get_text())
        if name:
            self.app.add_student(name)


class StudentsPage(StartPage):
    """Everybody on this computer, with whoever was here last already selected."""

    def __init__(self, app):
        super().__init__(app, "Welcome Back", "Who is typing today?")
        self.list = Gtk.ListBox(css_classes=["boxed-list", "people"], selection_mode=Gtk.SelectionMode.BROWSE,
                                activate_on_single_click=False)
        self.list.update_property([Gtk.AccessibleProperty.LABEL], ["Students"])
        self.list.connect("row-activated", lambda _l, _r: self.enter())
        self.panel.append(self.list)
        new = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        r = Adw.ButtonRow(title="I am new here…", start_icon_name="list-add-symbolic")
        r.connect("activated", lambda _r: app.nav.push(NewStudentPage(app, True)))
        new.append(r)
        self.panel.append(new)
        buttons = Gtk.CenterBox()
        buttons.set_start_widget(self.button("_Remove…", self.remove))
        buttons.set_end_widget(self.button("_Continue", self.enter, "suggested-action"))
        self.panel.append(buttons)
        self.show_students()

    def show_students(self):
        self.list.remove_all()
        for s in students():
            seen = datetime.date.fromtimestamp(s["when"]).isoformat()
            r = Adw.ActionRow(title=GLib.markup_escape_text(s["name"] or "No name"), activatable=True,
                              title_lines=1, subtitle=f"{s['level']} keys, last seen {seen}")
            r.add_prefix(Adw.Avatar(size=36, text=s["name"], show_initials=True))
            r.student = s
            self.list.append(r)
        self.list.select_row(self.list.get_row_at_index(0))

    def begin(self):
        r = self.list.get_selected_row()
        if r:
            r.grab_focus()

    def enter(self):
        r = self.list.get_selected_row()
        if r:
            self.app.switch_to(r.student["path"])

    def remove(self):
        def removed():
            if students():
                self.show_students()
                self.begin()
            else:
                self.app.ask_who()
        r = self.list.get_selected_row()
        if r:
            self.app.remove_student(r.student, removed)
