"""Who is typing? What Welcome shows on starting, and to change to another student."""
import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

from . import APP_ID, NAME
from .course import students, tidy_name


def after_painting(widget, action):
    """When widgets come and go, GTK moves the focus after painting, so taking the keyboard has to wait for that."""
    frames = iter(range(3))

    def tick(*_a):
        if next(frames, None) is not None:
            return GLib.SOURCE_CONTINUE
        action()
        return GLib.SOURCE_REMOVE
    widget.add_tick_callback(tick)


class StartPage(Adw.Bin):
    """The app's name and a question, with room for the answer in self.panel."""

    def __init__(self, app, heading, text):
        super().__init__()
        self.app = app
        icon = Gtk.Image(icon_name=APP_ID, pixel_size=112)
        name = Gtk.Label(label=heading, css_classes=["title-1"], wrap=True, justify=Gtk.Justification.CENTER)
        self.panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=12, margin_bottom=24,
                             margin_start=12, margin_end=12)
        top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for w in (icon, name, Gtk.Label(label=text, wrap=True, justify=Gtk.Justification.CENTER)):
            top.append(w)
        self.panel.append(top)
        view = Gtk.ScrolledWindow(child=Adw.Clamp(child=self.panel, maximum_size=592),
                                  hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        # a low window has no room for the picture as well, nor a very low one for the heading
        whole = Adw.BreakpointBin(child=view, width_request=320, height_request=200)
        for height, hidden in ((540, (icon,)), (340, (icon, name))):       # the last that fits is used
            low = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(f"max-height: {height}sp"))
            for w in hidden:
                low.add_setter(w, "visible", False)
            whole.add_breakpoint(low)
        self.set_child(whole)

    def ask(self):
        """Take the keyboard; not done for someone who is only passing through the sidebar."""
        after_painting(self, self.begin)

    def begin(self):
        """Put the keyboard where it is wanted."""

    def on_escape(self, action):
        keys = Gtk.ShortcutController()
        keys.add_shortcut(Gtk.Shortcut.new(Gtk.ShortcutTrigger.parse_string("Escape"),
                                           Gtk.CallbackAction.new(lambda *_a: action() or True)))
        self.add_controller(keys)

    def button(self, label, action, *looks):
        b = Gtk.Button(label=label, use_underline=True, css_classes=["pill", *looks])
        b.connect("clicked", lambda _b: action())
        return b


class NewStudentPage(StartPage):
    def __init__(self, app, back=None):
        super().__init__(app, "Welcome, New User!", "What should we call you? Lessons, tests and scores are kept "
                                                    "separately for each person.")
        self.entry = Adw.EntryRow(title="Your name", max_length=40)
        box = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        box.append(self.entry)
        self.taken = Gtk.Label(label="Somebody here already goes by that name.", css_classes=["error"], wrap=True,
                               xalign=0, visible=False)
        self.go = self.button("_Continue", self.enter, "suggested-action")
        buttons = Gtk.Box(spacing=12, halign=Gtk.Align.END)
        if back:
            buttons.append(self.button("C_ancel", back))
            self.on_escape(back)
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
        super().__init__(app, NAME, "Who is typing today?")
        self.list = Gtk.ListBox(css_classes=["people"], show_separators=True, selection_mode=Gtk.SelectionMode.BROWSE,
                                activate_on_single_click=False)
        self.list.update_property([Gtk.AccessibleProperty.LABEL], ["Students"])
        self.list.connect("row-activated", lambda _l, _r: self.enter())
        # as many as the window has room for; the rest scroll, so that the buttons below stay in sight
        self.scroller = Gtk.ScrolledWindow(child=self.list, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                           propagate_natural_height=True, overflow=Gtk.Overflow.HIDDEN)
        self.scroller.set_css_classes(["card", "undershoot-top", "undershoot-bottom"])     # a shade where there is more
        self.panel.append(self.scroller)
        new = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        r = Adw.ButtonRow(title="I am new here…", start_icon_name="list-add-symbolic")
        r.connect("activated", lambda _r: app.ask_name())
        new.append(r)
        self.panel.append(new)
        buttons = Gtk.CenterBox()
        buttons.set_start_widget(self.button("_Remove…", self.remove))
        buttons.set_end_widget(self.button("_Continue", self.enter, "suggested-action"))
        self.panel.append(buttons)
        self.on_escape(lambda: app.entered and app.show_overview())
        self.show_students()

    def show_students(self):
        self.list.remove_all()
        everybody = students()
        self.scroller.set_min_content_height(56 * min(2, len(everybody)))
        for s in everybody:
            seen = datetime.date.fromtimestamp(s["when"]).isoformat()
            here = self.app.entered and s["path"] == self.app.course.path
            r = Adw.ActionRow(title=GLib.markup_escape_text(s["name"] or "No name"), activatable=True,
                              title_lines=1, subtitle="Here now" if here else f"{s['level']} keys, last seen {seen}")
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
