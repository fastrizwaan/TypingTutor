"""Custom-drawn widgets: the typing box, the fingering chart and the key graphs."""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, GObject, Graphene, Gsk, Gtk, Pango

from . import style

FINGERS = ["little", "ring", "middle", "index", "index", "middle", "ring", "little"]
KEY_ROWS = [("`1234567890-=", "~!@#$%^&*()_+", 0.0),
            ("qwertyuiop[]\\", "QWERTYUIOP{}|", 1.5),
            ("asdfghjkl;'", "ASDFGHJKL:\"", 1.8),
            ("zxcvbnm,./", "ZXCVBNM<>?", 2.3)]
PAD_ROWS = ["789", "456", "123", "0."]
REACH = {"a": "`1qaz", "s": "2wsx", "d": "3edc", "f": "45rtfgvb",         # home key: keys its finger types
         "j": "67yuhjnm", "k": "8ik,", "l": "9ol.", ";": "0p;/-=[]'\\"}
HOME = {c: i for i, c in enumerate(REACH)}


def home_of(key):
    """The home key of the finger that types `key`."""
    key = key.lower()
    for low, high, _x in KEY_ROWS:
        if key in high:
            key = low[high.index(key)]
    return next((home for home, keys in REACH.items() if key in keys), "")


def finger_of(key):
    home = home_of(key)
    return f"{'left' if home in 'asdf' else 'right'} {FINGERS[HOME[home]]} finger"


def rgba(text):
    c = Gdk.RGBA()
    c.parse(text)
    return c


def faded(c, alpha):
    c = c.copy()
    c.alpha *= alpha
    return c


def accent():
    return rgba(style.current["accent"])


def error_colour():
    return rgba("#ff7b63" if Adw.StyleManager.get_default().get_dark() else "#c01c28")


def draw_text(snap, layout, x, y, colour):
    snap.save()
    snap.translate(Graphene.Point().init(x, y))
    snap.append_layout(layout, colour)
    snap.restore()


def fill_round(snap, x, y, w, h, radius, colour, border=None):
    rect = Graphene.Rect().init(x, y, w, h)
    rr = Gsk.RoundedRect()
    rr.init_from_rect(rect, radius)
    snap.push_rounded_clip(rr)
    snap.append_color(colour, rect)
    snap.pop()
    if border:
        snap.append_border(rr, [1.0] * 4, [border] * 4)


def triangle(snap, cx, y, size, up, colour):
    b = Gsk.PathBuilder()
    tip, base = (y, y + size) if up else (y + size, y)
    b.move_to(cx, tip)
    b.line_to(cx - size * .6, base)
    b.line_to(cx + size * .6, base)
    b.close()
    snap.append_fill(b.to_path(), Gsk.FillRule.WINDING, colour)


class TypingBox(Gtk.Widget):
    """Lines to copy: up arrow under the next key, down arrows over mistakes."""
    __gtype_name__ = "TypingBox"

    def __init__(self):
        super().__init__(hexpand=True)
        self.add_css_class("typing-box")
        self.run = None
        self.columns = 44
        self.set_overflow(Gtk.Overflow.HIDDEN)

    def set_run(self, run, columns=None):
        self.run = run
        self.columns = max([columns or 0, 12] + [len(x) + 1 for x in run.lines])
        self.refresh()
        self.queue_resize()

    def refresh(self):
        if self.run and not self.run.done:
            line = self.run.lines[self.run.row]
            nxt = {"\n": "Enter", " ": "space"}.get(self.run.expected, self.run.expected)
            self.update_property([Gtk.AccessibleProperty.LABEL], [f"{line}. Next key: {nxt}"])
        self.queue_draw()

    def _layout(self, size):
        layout = self.create_pango_layout("0")
        font = Pango.FontDescription("monospace")
        font.set_absolute_size(size * Pango.SCALE)
        layout.set_font_description(font)
        return layout

    def _size(self, width):
        lay = self._layout(100)
        return max(12.0, min(34.0, 100 * (width - 32) / (lay.get_size()[0] / Pango.SCALE * self.columns)))

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, orientation, for_size):
        if orientation == Gtk.Orientation.HORIZONTAL:
            return 280, 760, -1, -1
        rows = len(self.run.lines) if self.run else 1
        size = self._size(for_size if for_size > 0 else 280)
        h = int(rows * size * 2.35 + 24)
        return h, h, -1, -1

    def do_snapshot(self, snap):
        if not self.run:
            return
        run, width = self.run, self.get_width()
        size = self._size(width)
        lay = self._layout(size)
        cw = lay.get_size()[0] / Pango.SCALE
        ch = lay.get_size()[1] / Pango.SCALE
        ink, red, blue = self.get_color(), error_colour(), accent()
        spare = width - 32 - cw * self.columns
        # lines wider than the window slide along with the cursor
        x0 = 16 + (spare / 2 if spare >= 0 else max(spare, min(0, (width - 32) / 2 - run.col * cw)))
        row_h = size * 2.35
        arrow = size * .42
        for r, line in enumerate(run.lines):
            top = 12 + r * row_h
            ty = top + arrow + 2
            past = r < run.row
            done = len(line) if past else run.col if r == run.row else 0
            for part, start, colour in ((line[:done], 0, faded(ink, .45)), (line[done:], done, ink)):
                if part:
                    lay.set_text(part, -1)
                    draw_text(snap, lay, x0 + start * cw, ty, colour)
            for c in run.errors[r]:
                snap.append_color(faded(red, .22), Graphene.Rect().init(x0 + c * cw, ty, cw, ch))
                triangle(snap, x0 + (c + .5) * cw, top, arrow, False, red)
            if r == run.row:
                triangle(snap, x0 + (run.col + .5) * cw, ty + ch, arrow, True, blue)


class KeyboardChart(Gtk.Widget):
    """The fingering chart. `target` is highlighted along with its home key."""
    __gtype_name__ = "KeyboardChart"

    def __init__(self, pad=False):
        super().__init__(halign=Gtk.Align.CENTER)
        self.pad, self.target, self.home = pad, "", ""
        self.update_property([Gtk.AccessibleProperty.LABEL], ["Fingering chart"])

    def show_key(self, target, home=""):
        self.target, self.home = target, home
        self.queue_draw()

    def do_measure(self, orientation, for_size):
        if self.pad:
            n = 150 if orientation == Gtk.Orientation.HORIZONTAL else 164
        else:
            n = 560 if orientation == Gtk.Orientation.HORIZONTAL else 204
        return (280 if n == 560 else n), n, -1, -1

    def _keys(self):
        if self.pad:
            for r, row in enumerate(PAD_ROWS):
                x = 0.0
                for c in row:
                    w = 2.0 if c == "0" else 1.0
                    yield c, "", x, r, w
                    x += w
            yield "+", "", 3.0, 0, 1.0
            return
        for r, (low, high, x) in enumerate(KEY_ROWS):
            for i, c in enumerate(low):
                yield c, high[i], x + i, r, 1.0
        yield "Shift", "", 0.0, 3, 2.2
        yield "Shift", "", 12.3, 3, 1.7
        yield " ", "", 4.3, 4, 5.4

    def do_snapshot(self, snap):
        cols, rows = (4, 4) if self.pad else (14, 5)
        u = min(self.get_width() / cols, self.get_height() / rows)
        x0 = (self.get_width() - u * cols) / 2
        ink, blue = self.get_color(), accent()
        font = Pango.FontDescription("sans")
        font.set_absolute_size(u * .36 * Pango.SCALE)
        t = self.target
        needs_shift = bool(t) and not self.pad and (t.isupper() or any(t in r[1] for r in KEY_ROWS))
        side = 0
        for low, high, x, *_ in self._keys():       # which hand types the target?
            if t and (t == low or t == high):
                side = 1 if x < 6.4 else 2
        for low, high, x, r, w in self._keys():
            px, py, pw, ph = x0 + x * u + 1.5, r * u + 1.5, w * u - 3, u - 3
            hit = bool(t) and t in (low, high)
            if low == "Shift" and needs_shift:      # the Shift under the other hand
                hit = (x > 6) == (side == 1)
            home = bool(self.home) and low == self.home and not hit
            resting = low in ("456" if self.pad else HOME)
            back = rgba(style.current["fill"]) if hit else faded(blue, .3) if home else faded(ink, .16 if resting else .07)
            fill_round(snap, px, py, pw, ph, 5, back, blue if home else None)
            colour = rgba("white") if hit else ink
            label = low.upper() if low.isalpha() and len(low) == 1 else low
            if high and not high.isalpha():
                label = f"{high} {low}"
            lay = self.create_pango_layout(label)
            f = font.copy()
            if len(label) > 1:
                f.set_absolute_size(u * .28 * Pango.SCALE)
            lay.set_font_description(f)
            lw, lh = lay.get_pixel_size()
            draw_text(snap, lay, px + (pw - lw) / 2, py + (ph - lh) / 2, colour)


class ThemePreview(Gtk.Widget):
    """A small picture of the window in some theme."""
    __gtype_name__ = "ThemePreview"

    def __init__(self, theme):
        super().__init__()
        self.theme = theme

    def do_measure(self, orientation, _for_size):
        n = 84 if orientation == Gtk.Orientation.HORIZONTAL else 54
        return n, n, -1, -1

    def do_snapshot(self, snap):
        t, w, h = self.theme, self.get_width(), self.get_height()
        fill_round(snap, 0, 0, w, h, 8, rgba(t["frame"]))
        fill_round(snap, 4, 4, w * .68, h - 8, 5, rgba(t["panel"]))
        fill_round(snap, w * .68, 12, w * .26, 8, 3, rgba(t["panel"]))
        fill_round(snap, 10, 12, w * .36, 5, 2, rgba(t["accent"]))
        fill_round(snap, 10, 23, w * .52, 10, 3, rgba(t["card"]), faded(rgba(t["accent"]), .3))
        fill_round(snap, 10, 38, w * .24, 7, 3, rgba(t["fill"]))
        for i in range(2):
            fill_round(snap, w * .77, 26 + 9 * i, w * .16, 3, 1, faded(rgba(t["frame_fg"]), .8))


# Colours: first two slots of a palette checked for colour-blind separation.
SERIES = {False: ("#257de0", "#f47230"), True: ("#338ced", "#e76624")}


class KeyGraph(Gtk.Widget):
    """One pair of bars (this session, history) for every key taught."""
    __gtype_name__ = "KeyGraph"
    LEFT, BOTTOM, TOP = 44, 26, 12
    SLOT = 22

    def __init__(self, unit, top_value):
        super().__init__(hexpand=True)
        self.unit, self.minimum_top, self.rows, self.hover = unit, top_value, [], None
        self.goal = None
        self.set_has_tooltip(True)
        self.connect("query-tooltip", self._tooltip)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", lambda _c, x, _y: self._hover(self._at(x)))
        motion.connect("leave", lambda _c: self._hover(None))
        self.add_controller(motion)

    def set_rows(self, rows, goal=None):
        """rows: (key, session value or None, history value or None)"""
        self.rows, self.goal = rows, goal
        text = "; ".join(f"{k}: session {s if s is not None else '-'}, history {h if h is not None else '-'}"
                         for k, s, h in rows)
        self.update_property([Gtk.AccessibleProperty.LABEL], [f"{self.unit} per key. {text}"])
        self.queue_resize()
        self.queue_draw()

    def _hover(self, i):
        if i != self.hover:
            self.hover = i
            self.queue_draw()

    def _at(self, x):
        i = int((x - self.LEFT) // self.SLOT)
        return i if 0 <= i < len(self.rows) and x >= self.LEFT else None

    def _tooltip(self, _w, x, _y, _kb, tip):
        i = self._at(x)
        if i is None:
            return False
        k, s, h = self.rows[i]
        say = lambda v: "not typed yet" if v is None else f"{v} {self.unit}"
        tip.set_text(f"Key  {k}\nThis session: {say(s)}\nHistory: {say(h)}")
        return True

    def do_measure(self, orientation, _for_size):
        if orientation == Gtk.Orientation.HORIZONTAL:
            w = self.LEFT + self.SLOT * len(self.rows) + 12
            return w, w, -1, -1
        return 220, 220, -1, -1

    def do_snapshot(self, snap):
        ink = self.get_color()
        dark = Adw.StyleManager.get_default().get_dark()
        blue, orange = map(rgba, SERIES[dark])
        w, h = self.get_width(), self.get_height()
        plot = h - self.BOTTOM - self.TOP
        values = [v for _, a, b in self.rows for v in (a, b) if v is not None]
        top = max(values + [self.minimum_top, self.goal or 0])
        step = next(s for s in (10, 20, 25, 50, 100, 200, 500, 1000, 10000) if top / s <= 5)
        top = -(-top // step) * step
        y = lambda v: self.TOP + plot * (1 - v / top)

        def text(s, x, cy, align=0.5, alpha=.65):
            lay = self.create_pango_layout(s)
            f = Pango.FontDescription("sans")
            f.set_absolute_size(11 * Pango.SCALE)
            lay.set_font_description(f)
            tw, th = lay.get_pixel_size()
            draw_text(snap, lay, x - tw * align, cy - th / 2, faded(ink, alpha))

        for v in range(0, int(top) + 1, step):
            snap.append_color(faded(ink, .25 if v == 0 else .1),
                              Graphene.Rect().init(self.LEFT, round(y(v)), w - self.LEFT, 1))
            text(str(v), self.LEFT - 8, y(v), 1)
        if self.hover is not None and self.hover < len(self.rows):
            snap.append_color(faded(ink, .07), Graphene.Rect().init(
                self.LEFT + self.hover * self.SLOT, self.TOP, self.SLOT, plot))
        for i, (k, *pair) in enumerate(self.rows):
            x = self.LEFT + i * self.SLOT + 3
            for j, (v, colour) in enumerate(zip(pair, (blue, orange))):
                if v:
                    bh = max(2, plot * v / top)
                    rr = Gsk.RoundedRect()
                    r, z = Graphene.Size().init(3, min(3, bh)), Graphene.Size().init(0, 0)
                    rect = Graphene.Rect().init(x + j * 8, self.TOP + plot - bh, 6, bh)
                    rr.init(rect, r, r, z, z)
                    snap.push_rounded_clip(rr)
                    snap.append_color(colour, rect)
                    snap.pop()
            text(k, x + 7, h - self.BOTTOM / 2, alpha=.9)
        if self.goal:
            for gx in range(self.LEFT, w, 8):
                snap.append_color(faded(ink, .55), Graphene.Rect().init(gx, round(y(self.goal)), 4, 1))
            text("goal", w - 4, y(self.goal) - 8, 1)


def legend():
    box = Gtk.Box(spacing=18, halign=Gtk.Align.START, margin_start=12, margin_top=6)
    for i, name in enumerate(("This session", "History")):
        item = Gtk.Box(spacing=6)
        swatch = Gtk.DrawingArea(content_width=12, content_height=12, valign=Gtk.Align.CENTER)

        def draw(_a, cr, w, h, n=i):
            c = rgba(SERIES[Adw.StyleManager.get_default().get_dark()][n])
            cr.set_source_rgb(c.red, c.green, c.blue)
            cr.rectangle(0, 0, w, h)
            cr.fill()
        swatch.set_draw_func(draw)
        item.append(swatch)
        item.append(Gtk.Label(label=name, css_classes=["caption"]))
        box.append(item)
    return box
