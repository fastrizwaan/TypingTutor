"""Widgets of our own: the typing box, the fingering chart, the keyboard map and the graphs."""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, GObject, Graphene, Gsk, Gtk, Pango

from . import hands, style

FINGERS = ["little", "ring", "middle", "index", "index", "middle", "ring", "little"]
KEY_ROWS = [("`1234567890-=", "~!@#$%^&*()_+", 0.0),
            ("qwertyuiop[]\\", "QWERTYUIOP{}|", 1.5),
            ("asdfghjkl;'", "ASDFGHJKL:\"", 1.75),
            ("zxcvbnm,./", "ZXCVBNM<>?", 2.25)]
OTHER_KEYS = [("Backspace", 13, 0, 1.75), ("Tab", 0, 1, 1.5), ("Caps", 0, 2, 1.75), ("Enter", 12.75, 2, 2),
              ("Left Shift", 0, 3, 2.25), ("Right Shift", 12.25, 3, 2.5),
              ("Ctrl", 0, 4, 1.5), ("Super", 1.5, 4, 1), ("Alt", 2.5, 4, 1.5), (" ", 4, 4, 6.75),
              ("Alt", 10.75, 4, 1.5), ("Menu", 12.25, 4, 1), ("Ctrl", 13.25, 4, 1.5)]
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


def presses(c):
    """What to press for a character: [(key, home key of the finger for it)], with any Shift last."""
    if c == " ":
        return [(" ", "")]                         # a thumb, which has no home key
    if c == "\n":
        return [("Enter", ";")]
    home = home_of(c) if c else ""
    if not home:
        return []
    for low, high, _x in KEY_ROWS:
        if c in high:                              # Shift is for the other hand
            shift = ("Right Shift", ";") if home in "asdf" else ("Left Shift", "a")
            return [(low[high.index(c)], home), shift]
    return [(c, home)]


def pad_presses(c):
    """The same for the number pad, where each finger has a column."""
    if c == "+":
        return [("+", "+")]
    return next(([(c, {"0": "5", ".": "6"}.get(c) or "456"[row.index(c)])] for row in PAD_ROWS if c and c in row), [])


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


def mix(a, b, part):
    """Colour a with that part of colour b in it."""
    c = a.copy()
    for band in ("red", "green", "blue"):
        setattr(c, band, getattr(a, band) * (1 - part) + getattr(b, band) * part)
    return c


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
    """The fingering chart. The keys to press wear the colour of their finger, and a dashed line leads there
    from its home key. Fingers at rest have a strip of their colour on theirs. The board is tinted by the theme.
    If the student likes, hands lie on it, and the finger shows the way."""
    __gtype_name__ = "KeyboardChart"
    # by finger, little to index, for light and dark themes; all carry dark text
    COLOURS = {False: ("#f7c73c", "#6cc64c", "#55a5f7", "#f47474"), True: ("#d9c06c", "#93bf85", "#86b1dd", "#dc9494")}
    swapped, charts = {False: False, True: False}, set()     # for light and dark themes; the charts on screen
    hands, moving = "never", False                 # show them always, with new keys or never? and let them move?
    EDGE = .2                                      # the board around the keys, in keys
    SPLIT = (6, 6.5, 6.75, 7.25)                   # where the hands part, in each row above Space

    def __init__(self, pad=False, new=True):
        super().__init__(halign=Gtk.Align.CENTER)
        self.pad, self.new, self.target = pad, new, ""            # new: is it here to teach a new key?
        self.rest = hands.fingers(pad)
        self.tips = self.start = {name: f[0] for name, f in self.rest.items()}
        self.presses, self.tick, self.began, self.layers = {}, 0, None, (None, None, None)
        self.cols, self.rows = (4, 4) if pad else (14.75, 5)
        self.update_property([Gtk.AccessibleProperty.LABEL], ["Fingering chart"])

    def do_map(self):
        Gtk.Widget.do_map(self)
        self.charts.add(self)
        self._move()

    def do_unmap(self):
        self.charts.discard(self)
        self._stop()
        Gtk.Widget.do_unmap(self)

    @classmethod
    def swap(cls, light, dark):
        """Let the keys and the board around them change colours, or change back, in light and in dark themes."""
        cls.swapped = {False: light, True: dark}
        for chart in cls.charts:
            chart.queue_draw()

    @classmethod
    def show_hands(cls, shown, moving):
        """Lay hands on the keyboard, in every chart, and let them move or keep still."""
        if (shown, moving) != (cls.hands, cls.moving):
            cls.hands, cls.moving = shown, moving
            for chart in cls.charts:
                chart.queue_resize()
                chart._move()

    def show_key(self, target):
        if target != self.target:
            self.target = target
            self._move()
        self.queue_draw()

    def set_new(self, new):
        """Is there a new key to show from now on?"""
        if new != self.new:
            self.new = new
            self.queue_resize()
            self._move()

    # -- the hands ------------------------------------------------------------
    def handed(self):
        return self.hands == "always" or self.hands == "new" and self.new

    def _pressed(self):
        return dict((pad_presses if self.pad else presses)(self.target))

    def _goals(self):
        """Finger -> the nearest good place on the key it has to press."""
        places = {name: (x, y, w, h) for name, _high, x, y, w, h in self._keys()}
        goals = {}
        for name, home in self._pressed().items():
            finger = home or ">"                   # Space is for the right thumb
            (hx, hy), (x, y, w, h) = self.rest[finger][0], places[name]
            goals[finger] = min(max(hx, x + .5), x + w - .5), min(max(hy, y + .6), y + h - .4)
        return goals

    def _stop(self):
        if self.tick:
            self.remove_tick_callback(self.tick)
        self.tick = 0

    def _move(self):
        """Send the fingers from wherever they are to the new key."""
        self._stop()
        self.start, self.began, self.presses = self.tips, None, {}
        if not self.handed() or not self.get_mapped():
            return
        if self.moving and self.get_settings().get_property("gtk-enable-animations"):
            self.tick = self.add_tick_callback(self._ticked)
        else:
            home = {name: f[0] for name, f in self.rest.items()}
            self.tips = {**home, **hands.together(home, self._goals())}
            self.queue_draw()

    def _ticked(self, _w, clock):
        now = clock.get_frame_time() / 1e6
        self.began = now if self.began is None else self.began
        before = self.tips, self.presses
        home = {name: f[0] for name, f in self.rest.items()}
        self.tips, self.presses = hands.place(self.start, home, self._goals(), now - self.began)
        if (self.tips, self.presses) != before:
            self.queue_draw()
        if hands.done(now - self.began):
            self.tick = 0
            return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE

    def _size(self):
        """How many keys wide and high it all is."""
        beside = 2.4 if self.pad and self.handed() else 0                # room for the thumb and the arm
        return self.cols + 2 * self.EDGE + beside, self.rows + 2 * self.EDGE + (hands.BELOW if self.handed() else 0)

    def do_measure(self, orientation, _for_size):
        across = orientation == Gtk.Orientation.HORIZONTAL
        n = round(self._size()[0 if across else 1] * 40)
        return min(n, 280) if across else n, n, -1, -1

    def _keys(self):
        """Every key: its name, the character above it, if any, and its place."""
        if self.pad:
            for r, row in enumerate(PAD_ROWS):
                x = 0
                for c in row:
                    w = 2 if c == "0" else 1
                    yield c, "", x, r, w, 1
                    x += w
            yield "+", "", 3, 0, 1, 2
            yield "Enter", "", 3, 2, 1, 2
            return
        for r, (low, high, x) in enumerate(KEY_ROWS):
            for i, c in enumerate(low):
                yield c, high[i], x + i, r, 1.25 if c == "\\" else 1, 1
        for name, x, r, w in OTHER_KEYS:
            yield name, "", x, r, w, 1

    def _colour(self, home):
        finger = "+654".index(home) if self.pad else 3 if not home else min(HOME[home], 7 - HOME[home])
        return rgba(self.COLOURS[style.current["dark"]][finger])

    def do_snapshot(self, snap):
        wide, high = self._size()
        u = min(self.get_width() / wide, self.get_height() / high)
        x0 = (self.get_width() - u * self.cols) / 2
        y0 = (self.get_height() - u * high) / 2 + self.EDGE * u
        # keys and labels are kept, as only the hands between them move
        look = (self.get_width(), self.get_height(), self.target, self.handed(), *self.swapped.values(),
                *style.current.values())
        if self.layers[0] != look:
            below, above = Gtk.Snapshot(), Gtk.Snapshot()
            self._draw_keys(below, above, u, x0, y0)
            self.layers = look, below.to_node(), above.to_node()
        snap.append_node(self.layers[1])
        if self.handed():
            dark = style.current["dark"]
            active = {home or ">": self._colour(home) for home in self._pressed().values()}
            for name, part in self.presses.items():                  # a ring spreads from the press
                x, y = self.tips[name]
                b = Gsk.PathBuilder()
                b.add_circle(Graphene.Point().init(x0 + x * u, y0 + y * u), u * (.25 + .6 * part))
                snap.append_stroke(b.to_path(), Gsk.Stroke.new(u * .09), faded(active[name], 1 - part))
            hands.draw(snap, x0, y0, u, self.tips, self.rest, active, rgba("#b98263" if dark else "#eebd9c"),
                       rgba("#3b241a" if dark else "#8a5a42"), .6 if dark else .7)
        snap.append_node(self.layers[2])

    def _draw_keys(self, snap, above, u, x0, y0):
        """Draw the keyboard on snap, and what is on its keys on `above`."""
        edge = self.EDGE
        theme = style.current
        dark, ink, page = theme["dark"], rgba(theme["fg"]), rgba(theme["panel"])
        if dark:                                   # keys like the typing box, on a paler board
            plain = rgba(theme["card"])
            board, outline = mix(plain, ink, .1), mix(plain, rgba("black"), .35)
        else:                                      # keys like a pale window, or else like the page, on a white board
            pale = theme["frame_fg"] != "#ffffff"
            plain = mix(rgba(theme["frame2"]), page, .35) if pale else mix(page, ink, .12)
            board, outline = mix(rgba("white"), ink, .03), mix(plain, ink, .6)
        if self.swapped[dark]:
            plain, board = board, plain
        parting_colour = mix(board, ink, .45) if dark else outline
        mark = lambda home: mix(self._colour(home), rgba("black"), 0 if dark else .15)      # strips and lines are thin
        fill_round(snap, x0 - edge * u, y0 - edge * u, (self.cols + 2 * edge) * u, (self.rows + 2 * edge) * u,
                   u * .35, board, mix(board, rgba("black"), .18))
        keys = [(name, high, x0 + x * u, y0 + r * u, w * u, h * u) for name, high, x, r, w, h in self._keys()]
        middle = {name: (x + w / 2, y + h / 2) for name, _high, x, y, w, h in keys}
        pressed = self._pressed()
        resting = set("456+" if self.pad else HOME) - set(pressed.values())
        if not self.pad:                           # in the gaps between the keys
            parting = [(x0 + x * u, y0 + (r + end) * u) for r, x in enumerate(self.SPLIT) for end in (0, 1)]
            self._line(snap, parting, parting_colour, Gsk.Stroke.new(max(u * .05, 1)))
        for name, _high, x, y, w, h in keys:
            self._key(snap, x, y, w, h, u, plain, outline)
            if name in resting:
                fill_round(snap, x + w / 2 - u * .24, y + u * .13, u * .48, u * .08, u * .04, mark(name))
        for name, home in pressed.items():
            if home and home != name and not self.handed():
                line = Gsk.Stroke.new(max(u * .075, 1.5))
                line.set_dash([u * .15, u * .1])
                self._line(snap, [middle[home], middle[name]], mark(home), line)
        for name, high, x, y, w, h in keys:
            hit = name in pressed
            if hit:
                self._key(snap, x, y, w, h, u, self._colour(pressed[name]), outline)
            colour = rgba("#1c1c1c") if hit else faded(ink, .85)
            if name in ("5" if self.pad else "fj"):                  # the bumps to feel for
                fill_round(above, x + w / 2 - u * .1, y + h - u * .17, u * .2, max(u * .04, 1), 0, faded(colour, .5))
            self._label(above, name, high, x, y, w, h, u, colour)

    @staticmethod
    def _key(snap, x, y, w, h, u, colour, outline):
        """A low, rounded key, a little hollow at the top."""
        gap = u * .05
        bounds = Graphene.Rect().init(x + gap, y + gap, w - 2 * gap, h - 2 * gap)
        rect = Gsk.RoundedRect()
        rect.init_from_rect(bounds, u * .14)
        snap.push_rounded_clip(rect)
        snap.append_color(colour, bounds)
        for i in range(8):                         # the shade fades away downwards
            snap.append_color(faded(rgba("black"), .009), Graphene.Rect().init(x, y, w, u * (.1 + .07 * i)))
        snap.pop()
        snap.append_border(rect, [max(u * .03, 1)] * 4, [outline] * 4)

    @staticmethod
    def _line(snap, points, colour, stroke):
        b = Gsk.PathBuilder()
        b.move_to(*points[0])
        for p in points[1:]:
            b.line_to(*p)
        snap.append_stroke(b.to_path(), stroke, colour)

    # Pictures for keys that have no character, as lines around their middle, in hundredths of a key.
    ARROW = [(-16, 2), (0, -16), (16, 2), (7, 2), (7, 16), (-7, 16), (-7, 2), (-16, 2)]
    PICTURES = {"Left Shift": [ARROW], "Right Shift": [ARROW],
                "Caps": [[(x, y - 4) for x, y in ARROW[:4]] + [(7, 7), (-7, 7), (-7, -2), (-16, -2)],
                         [(-7, 15), (7, 15)]],
                "Backspace": [[(24, 0), (-24, 0)], [(-15, -8), (-24, 0), (-15, 8)]],
                "Enter": [[(20, -14), (20, 3), (-20, 3)], [(-12, -5), (-20, 3), (-12, 11)]],
                "Tab": [[(20, -8), (-20, -8)], [(-13, -14), (-20, -8), (-13, -2)], [(-22, -15), (-22, -1)],
                        [(-20, 9), (20, 9)], [(13, 3), (20, 9), (13, 15)], [(22, 2), (22, 16)]]}

    def _label(self, snap, name, high, x, y, w, h, u, ink):
        """Characters go in the middle of a key, and the rest small in its lower outer corner."""
        left = not self.pad and x + w / 2 < self.get_width() / 2
        if name in self.PICTURES:
            size = u * .0075
            cx, cy = x + u * .32 if left else x + w - u * .32, y + h - u * .28
            for line in self.PICTURES[name]:
                self._line(snap, [(cx + px * size, cy + py * size) for px, py in line], ink,
                           Gsk.Stroke.new(max(u * .03, 1)))
            return
        if high and not high.isalpha():
            lines = [(high, -.19, .27), (name, .17, .33)]
        else:
            lines = [(high or name, 0, .36 if len(name) == 1 else .22)]
        for text, dy, size in lines:
            lay = self.create_pango_layout(text)
            font = Pango.FontDescription("sans")
            font.set_absolute_size(u * size * Pango.SCALE)
            lay.set_font_description(font)
            tw, th = lay.get_pixel_size()
            if len(text) > 1:
                draw_text(snap, lay, x + u * .15 if left else x + w - u * .15 - tw, y + h - u * .11 - th, ink)
            else:
                draw_text(snap, lay, x + (w - tw) / 2, y + h / 2 + dy * u - th / 2, ink)


class ThemePreview(Gtk.Widget):
    """A small picture of the window in some theme, or in two, with half of each."""
    __gtype_name__ = "ThemePreview"

    def __init__(self, *themes):
        super().__init__()
        self.themes, self.flush, self.left = themes, False, False

    def set_layout(self, flush, left):
        self.flush, self.left = flush, left
        self.queue_draw()

    def do_measure(self, orientation, _for_size):
        n = 84 if orientation == Gtk.Orientation.HORIZONTAL else 54
        return n, n, -1, -1

    def do_snapshot(self, snap):
        w, h = self.get_width(), self.get_height()
        part = w / len(self.themes)
        for i, theme in enumerate(self.themes):
            snap.push_clip(Graphene.Rect().init(i * part, 0, part, h))
            self._draw(snap, theme, w, h)
            snap.pop()

    def _draw(self, snap, t, w, h):
        side = lambda x, wide: w - x - wide if self.left else x     # the same place, for either sidebar
        fill_round(snap, 0, 0, w, h, 8, rgba(t["frame"]))
        if self.flush:
            whole = Gsk.RoundedRect()
            whole.init_from_rect(Graphene.Rect().init(0, 0, w, h), 8)
            snap.push_rounded_clip(whole)
            snap.append_color(rgba(t["panel"]), Graphene.Rect().init(side(0, w * .7), 0, w * .7, h))
            snap.pop()
            fill_round(snap, side(w * .74, w * .22), 12, w * .22, 8, 3, rgba(t["panel"]))
        else:
            fill_round(snap, side(4, w * .68), 4, w * .68, h - 8, 5, rgba(t["panel"]))
            fill_round(snap, side(w * .68, w * .26), 12, w * .26, 8, 3, rgba(t["panel"]))
        x = side(4, w * .68) + 6
        fill_round(snap, x, 12, w * .36, 5, 2, rgba(t["accent"]))
        fill_round(snap, x, 23, w * .52, 10, 3, rgba(t["card"]), faded(rgba(t["accent"]), .3))
        fill_round(snap, x, 38, w * .24, 7, 3, rgba(t["fill"]))
        for i in range(2):
            fill_round(snap, side(w * .77, w * .16), 26 + 9 * i, w * .16, 3, 1, faded(rgba(t["frame_fg"]), .8))


class KeyMap(Gtk.Grid):
    """The keyboard, each key showing how it is going. Pressing one calls chosen(character)."""
    __gtype_name__ = "KeyMap"
    STATES = {"settled": "Settled", "practising": "Practising", "to come": "To come"}

    def __init__(self, chosen):
        super().__init__(column_homogeneous=True, hexpand=True)
        self.chosen, self.keys = chosen, []
        self.update_property([Gtk.AccessibleProperty.LABEL], ["Your keys"])
        for r, (low, high, x) in enumerate(KEY_ROWS):
            for i, c in enumerate(low):
                b = Gtk.Button(css_classes=["mapkey"], child=Gtk.Label(justify=Gtk.Justification.CENTER))
                b.connect("clicked", self._clicked)
                b.chars, b.both = [], (c,) if c.isalpha() else (c, high[i])
                self.attach(b, round((x + i) * 4), r, 4, 1)          # in quarters of a key
                self.keys.append(b)

    def show_course(self, course, name, speed):
        """name(char) and speed(char) put a key and its speed into words."""
        for b in self.keys:
            states = {c: course.state(c) for c in b.both}
            b.chars = [c for c in b.both if states[c]]
            main = states[b.chars[0]] if b.chars else ""             # a key wears the colour of its first character
            b.set_css_classes(["mapkey", main.replace(" ", "-") or "off"])
            b.set_sensitive(bool(b.chars))
            faint = lambda c: "" if states[c] in ("settled", "practising") else ' alpha="55%"'
            b.get_child().set_markup("\n".join(f"<span{faint(c)}>{GLib.markup_escape_text(name(c))}</span>"
                                               for c in reversed(b.both)))
            about = [", ".join(filter(None, (f"{name(c)}  {self.STATES[states[c]].lower()}", speed(c)))) for c in b.chars]
            b.set_tooltip_text("\n".join(about) or None)
            b.update_property([Gtk.AccessibleProperty.LABEL], ["; ".join(about) or f"{name(b.both[0])}  not chosen"])

    def _clicked(self, b):
        if len(b.chars) == 1:
            self.chosen(b.chars[0])
            return
        box = Gtk.Box(spacing=6)                   # two characters on this key: which one?
        pop = Gtk.Popover(child=box)
        pop.set_parent(b)
        pop.connect("closed", lambda p: GLib.idle_add(p.unparent))
        for c in b.chars:
            pick = Gtk.Button(label=c, css_classes=["flat"], tooltip_text=f"Practise {c}")
            pick.connect("clicked", lambda _b, c=c: (pop.popdown(), self.chosen(c)))
            box.append(pick)
        pop.popup()


class MapLegend(Gtk.FlowBox):
    """What the colours of the keyboard map mean, and how many keys there are of each."""
    __gtype_name__ = "MapLegend"

    def __init__(self):
        super().__init__(selection_mode=Gtk.SelectionMode.NONE, halign=Gtk.Align.CENTER, column_spacing=12,
                         max_children_per_line=3, can_focus=False, can_target=False)
        self.labels = {}
        for state in KeyMap.STATES:
            item = Gtk.Box(spacing=8)
            item.append(Gtk.Box(css_classes=["mapkey", "swatch", state.replace(" ", "-")], valign=Gtk.Align.CENTER))
            self.labels[state] = Gtk.Label(css_classes=["caption", "numeric"])
            item.append(self.labels[state])
            self.append(item)

    def show_course(self, course):
        states = [course.state(c) for c in course.wanted()]
        for state, label in self.labels.items():
            label.set_text(f"{KeyMap.STATES[state]}  {states.count(state)}")


# Colours: first two slots of a palette checked for colour-blind separation.
SERIES = {False: ("#257de0", "#f47230"), True: ("#338ced", "#e76624")}


class Graph(Gtk.Widget):
    """What the graphs share: a scale, a goal, and columns that light up and explain themselves."""
    __gtype_name__ = "TypingGraph"
    LEFT, RIGHT, BOTTOM, TOP = 44, 0, 26, 12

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

    def _show(self, rows, goal, text):
        self.rows, self.goal = rows, goal
        self.update_property([Gtk.AccessibleProperty.LABEL], [text])
        self.queue_resize()
        self.queue_draw()

    def _hover(self, i):
        if i != self.hover:
            self.hover = i
            self.queue_draw()

    def _tooltip(self, _w, x, _y, _kb, tip):
        i = self._at(x)
        if i is None:
            return False
        tip.set_text(self._about(self.rows[i]))
        return True

    def _text(self, snap, s, x, cy, align=0.5, alpha=.65):
        lay = self.create_pango_layout(s)
        f = Pango.FontDescription("sans")
        f.set_absolute_size(11 * Pango.SCALE)
        lay.set_font_description(f)
        tw, th = lay.get_pixel_size()
        draw_text(snap, lay, x - tw * align, cy - th / 2, faded(self.get_color(), alpha))

    def _scale(self, snap, values):
        """Draw the lines behind the values. Returns the function from a value to its height."""
        ink, right = self.get_color(), self.get_width() - self.RIGHT
        plot = self.get_height() - self.BOTTOM - self.TOP
        top = max(values + [self.minimum_top, self.goal or 0])
        step = next(s for s in (10, 20, 25, 50, 100, 200, 500, 1000, 10000) if top / s <= 5)
        top = -(-top // step) * step
        y = lambda v: self.TOP + plot * (1 - v / top)
        for v in range(0, int(top) + 1, step):
            snap.append_color(faded(ink, .25 if v == 0 else .1),
                              Graphene.Rect().init(self.LEFT, round(y(v)), right - self.LEFT, 1))
            self._text(snap, str(v), self.LEFT - 8, y(v), 1)
        return y

    def _goal_line(self, snap, y):
        for gx in range(self.LEFT, self.get_width() - self.RIGHT, 8):
            snap.append_color(faded(self.get_color(), .55), Graphene.Rect().init(gx, round(y(self.goal)), 4, 1))


class KeyGraph(Graph):
    """One pair of bars (this session, history) for every key taught."""
    __gtype_name__ = "KeyGraph"
    SLOT = 22

    def set_rows(self, rows, goal=None):
        """rows: (key, session value or None, history value or None)"""
        text = "; ".join(f"{k}: session {s if s is not None else '-'}, history {h if h is not None else '-'}"
                         for k, s, h in rows)
        self._show(rows, goal, f"{self.unit} per key. {text}")

    def _at(self, x):
        i = int((x - self.LEFT) // self.SLOT)
        return i if 0 <= i < len(self.rows) and x >= self.LEFT else None

    def _about(self, row):
        k, s, h = row
        say = lambda v: "not typed yet" if v is None else f"{v} {self.unit}"
        return f"Key  {k}\nThis session: {say(s)}\nHistory: {say(h)}"

    def do_measure(self, orientation, _for_size):
        if orientation == Gtk.Orientation.HORIZONTAL:
            w = self.LEFT + self.SLOT * len(self.rows) + 12
            return w, w, -1, -1
        return 220, 220, -1, -1

    def do_snapshot(self, snap):
        blue, orange = map(rgba, SERIES[Adw.StyleManager.get_default().get_dark()])
        w, h = self.get_width(), self.get_height()
        y = self._scale(snap, [v for _, a, b in self.rows for v in (a, b) if v is not None])
        floor = y(0)
        if self.hover is not None and self.hover < len(self.rows):
            snap.append_color(faded(self.get_color(), .07), Graphene.Rect().init(
                self.LEFT + self.hover * self.SLOT, self.TOP, self.SLOT, floor - self.TOP))
        for i, (k, *pair) in enumerate(self.rows):
            x = self.LEFT + i * self.SLOT + 3
            for j, (v, colour) in enumerate(zip(pair, (blue, orange))):
                if v:
                    bh = max(2, floor - y(v))
                    rr = Gsk.RoundedRect()
                    r, z = Graphene.Size().init(3, min(3, bh)), Graphene.Size().init(0, 0)
                    rect = Graphene.Rect().init(x + j * 8, floor - bh, 6, bh)
                    rr.init(rect, r, r, z, z)
                    snap.push_rounded_clip(rr)
                    snap.append_color(colour, rect)
                    snap.pop()
            self._text(snap, k, x + 7, h - self.BOTTOM / 2, alpha=.9)
        if self.goal:
            self._goal_line(snap, y)
            self._text(snap, "goal", w - 4, y(self.goal) - 8, 1)


class TestGraph(Graph):
    """Speed from one test to the next: a line with a dot for each."""
    __gtype_name__ = "TestGraph"
    RIGHT = 60                                     # room for the latest speed, and the word "goal"

    def __init__(self):
        super().__init__("WPM", 40)

    def set_tests(self, tests, goal):
        self._show(tests, goal, "Speed in each test. " + "; ".join(f"{t['date']}: {t['wpm']} WPM" for t in tests))

    def _x(self, i):
        first, last = self.LEFT + 12, self.get_width() - self.RIGHT - 8
        return first + (last - first) * i / max(1, len(self.rows) - 1)

    def _at(self, x):
        if not self.rows or not self.LEFT <= x <= self.get_width() - self.RIGHT + 8:
            return None
        return min(range(len(self.rows)), key=lambda i: abs(self._x(i) - x))

    def _about(self, t):
        return f"{t['wpm']} WPM, {t['accuracy']}% right\n{t['kind']}\n{t['date']}"

    def do_measure(self, orientation, _for_size):
        n = 240 if orientation == Gtk.Orientation.HORIZONTAL else 200
        return n, n, -1, -1

    def do_snapshot(self, snap):
        if not self.rows:
            return
        blue, card = rgba(SERIES[Adw.StyleManager.get_default().get_dark()][0]), rgba(style.current["card"])
        y = self._scale(snap, [t["wpm"] for t in self.rows])
        points = [(self._x(i), y(t["wpm"])) for i, t in enumerate(self.rows)]
        if self.goal:
            self._goal_line(snap, y)
        if self.hover is not None and self.hover < len(points):
            snap.append_color(faded(self.get_color(), .3), Graphene.Rect().init(
                round(points[self.hover][0]), self.TOP, 1, y(0) - self.TOP))
        path = Gsk.PathBuilder()
        path.move_to(*points[0])
        for point in points[1:]:
            path.line_to(*point)
        stroke = Gsk.Stroke.new(2)
        stroke.set_line_join(Gsk.LineJoin.ROUND)
        snap.append_stroke(path.to_path(), stroke, blue)
        for px, py in points:
            fill_round(snap, px - 6, py - 6, 12, 12, 6, card)        # a ring, to part the dot from the line
            fill_round(snap, px - 4, py - 4, 8, 8, 4, blue)
        (px, py), edge = points[-1], self.get_width() - self.RIGHT + 6
        self._text(snap, f"{self.rows[-1]['wpm']} WPM", edge, py, 0, .9)
        if self.goal:
            gy = y(self.goal)
            if abs(gy - py) < 14:                  # keep clear of the latest speed
                gy = py + (14 if gy >= py else -14)
            self._text(snap, "goal", edge, gy, 0)
        base = self.get_height() - self.BOTTOM / 2
        self._text(snap, self.rows[0]["date"], self.LEFT, base, 0)
        if self.rows[-1]["date"] != self.rows[0]["date"]:
            self._text(snap, self.rows[-1]["date"], self.get_width() - self.RIGHT, base, 1)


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
