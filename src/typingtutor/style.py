"""The look of the app: a coloured window with the page set into it, in a choice of themes."""
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk

# frame: the window, top and bottom, and its text. panel: the page set into it.
# accent: marks and coloured text. fill: buttons, which carry white text.
THEMES = {
    "system": dict(name="Follow System"),          # the rest is filled in by _follow()
    "midnight": dict(name="Midnight", dark=True, frame="#2f3a66", frame2="#26305a", frame_fg="#dfe6fb",
                     panel="#171d33", fg="#e8ecfa", card="#212945",
                     accent="#8ab4ff", fill="#4a66e0"),
    "ocean": dict(name="Ocean", dark=True, frame="#12485a", frame2="#0c3040", frame_fg="#d5eef5",
                  panel="#08171f", fg="#e4f3f7", card="#10262f",
                  accent="#2dd4bf", fill="#0e7490"),
    "plum": dict(name="Plum", dark=True, frame="#48225c", frame2="#321844", frame_fg="#f1dff8",
                 panel="#180e20", fg="#f6ecfa", card="#281834",
                 accent="#f0a0f5", fill="#a21caf"),
    "meadow": dict(name="Meadow", dark=False, frame="#7364d8", frame2="#5443b4", frame_fg="#ffffff",
                   panel="#eef9d8", fg="#25301c", card="#fbfff2",
                   accent="#4a3bb0", fill="#5b4ac2"),
    "sky": dict(name="Sky", dark=False, frame="#c9dafa", frame2="#afc6f1", frame_fg="#1e2a4a",
                panel="#f5f8ff", fg="#1e2540", card="#ffffff",
                accent="#1d4fc4", fill="#2f5fdc"),
    # like Sky: a pale window, and a paler page of the same colour
    "mint": dict(name="Mint", dark=False, frame="#c4ead6", frame2="#a6d9bf", frame_fg="#14382a",
                 panel="#f3fcf7", fg="#173327", card="#ffffff",
                 accent="#0f6b47", fill="#1a7a54"),
    "blossom": dict(name="Blossom", dark=False, frame="#fad3e0", frame2="#f0b6cb", frame_fg="#4a1a2e",
                    panel="#fff6f9", fg="#3d1c2a", card="#ffffff",
                    accent="#a82559", fill="#c2336b"),
    # like Meadow: a strong window, and a pale page of another colour
    "orchard": dict(name="Orchard", dark=False, frame="#2f7d5b", frame2="#1f5f44", frame_fg="#ffffff",
                    panel="#fdf6dc", fg="#2f2a18", card="#fffdf3",
                    accent="#1f6b4a", fill="#26734f"),
    "lagoon": dict(name="Lagoon", dark=False, frame="#1f7a8c", frame2="#155a69", frame_fg="#ffffff",
                   panel="#ffeee3", fg="#36241b", card="#fffaf6",
                   accent="#14606f", fill="#1b6e7f"),
    # the colours of the app's icon
    "keycap": dict(name="Keycap", dark=False, frame="#1a5fb4", frame2="#154c91", frame_fg="#ffffff",
                   panel="#f6f5f4", fg="#241f31", card="#ffffff",
                   accent="#1a5fb4", fill="#1a5fb4"),
    # GNOME's own colours, as in libadwaita, with its usual blue
    "gnome-light": dict(name="GNOME Light", dark=False, frame="#ebebed", frame2="#ebebed", frame_fg="#323237",
                        panel="#fafafb", fg="#323237", card="#ffffff",
                        accent="#0461be", fill="#3584e4"),
    "gnome-dark": dict(name="GNOME Dark", dark=True, frame="#2e2e32", frame2="#2e2e32", frame_fg="#ffffff",
                       panel="#222226", fg="#ffffff", card="#343437",
                       accent="#81d0ff", fill="#3584e4"),
}
DEFAULT = "system"

CSS = """
:root {
  --accent-bg-color: %(fill)s;
  --accent-fg-color: #ffffff;
  --accent-color: %(accent)s;
  --window-bg-color: %(panel)s;
  --window-fg-color: %(fg)s;
  --view-bg-color: %(card)s;
  --view-fg-color: %(fg)s;
  --headerbar-bg-color: %(panel)s;
  --headerbar-fg-color: %(fg)s;
  --headerbar-backdrop-color: %(panel)s;
  --card-bg-color: %(card)s;
  --card-fg-color: %(fg)s;
  --card-shade-color: color-mix(in srgb, %(accent)s 16%%, transparent);
  --dialog-bg-color: %(panel)s;
  --dialog-fg-color: %(fg)s;
  --popover-bg-color: %(card)s;
  --popover-fg-color: %(fg)s;
}

/* A maximized or tiled window keeps its square corners. */
window.csd:not(.maximized):not(.fullscreen):not(.tiled):not(.tiled-top):not(.tiled-left):not(.tiled-right):not(.tiled-bottom) {
  --window-radius: 22px;
}

/* The window is one colour all round, and each page paints it, so nothing shows through as pages slide. */
.main-window, .main-window navigation-view-page {
  background-color: %(frame2)s;
  background-image: linear-gradient(to bottom, %(frame)s, %(frame2)s);
}
.main-window overlay-split-view, .main-window .sidebar-pane {
  background: none;
  border: none;
  box-shadow: none;
}
/* Lessons, tests and the game fill the window; only the main page, beside the sidebar, is set into it. */
.content-panel {
  color: %(fg)s;
  background-color: %(panel)s;
}
/* They can take the sidebar's colour instead; then what lies on it takes the page's. */
.main-window.deep .content-panel:not(.beside) {
  --accent-color: %(frame_fg)s;
  --headerbar-fg-color: %(frame_fg)s;
  color: %(frame_fg)s;
  background: none;
}
.main-window.deep .content-panel:not(.beside) button.pill.suggested-action {
  color: %(deep_text)s;
  background: %(deep_button)s;
}
.main-window.deep .content-panel:not(.beside) .dim-label { opacity: .85; }
.main-window.deep .key-chart {
  padding: 12px;
  border-radius: 12px;
  color: %(fg)s;
  background-color: %(card)s;
}
.content-panel.beside { margin: 10px 0 10px 10px; border-radius: 14px; }
.main-window.narrow .content-panel.beside { margin: 6px; }
.main-window.left:not(.narrow):not(.flush) .content-panel.beside { margin: 10px 10px 10px 0; }
/* Or, if the student likes it better, the page reaches the edges and a line parts it from the sidebar. */
.main-window.flush .content-panel.beside { margin: 0; border-radius: 0; }
.main-window.flush:not(.narrow) .content-panel.beside {
  border-right: 1px solid color-mix(in srgb, %(frame_fg)s 25%%, %(frame)s);
}
.main-window.flush.left:not(.narrow) .content-panel.beside {
  border-right: none;
  border-left: 1px solid color-mix(in srgb, %(frame_fg)s 25%%, %(frame)s);
}
/* With no header above them (bare), pages need room at the top; it scrolls away with the page. */
.main-window.bare .content-panel.beside viewport > clamp { margin-top: 24px; }

.main-window.bare .content-panel.beside .pages { margin-top: 24px; }
.main-window.bare .content-panel.beside .paged viewport > clamp { margin-top: 0; }

.main-window .card, .main-window list.boxed-list {
  box-shadow: 0 0 0 1px color-mix(in srgb, %(accent)s 18%%, transparent);
}
.main-window levelbar block.filled { background-color: %(accent)s; }

/* The sidebar lies on the window; the chosen tab grows out of the panel beside it. */
.side, .brand { color: %(frame_fg)s; }
.side-list { background: none; padding: 0; color: %(frame_fg)s; }
.side-list > row {
  margin: 2px 12px 2px 0;
  padding: 0 14px;
  min-height: 42px;
  border-radius: 0 12px 12px 0;
  color: %(frame_fg)s;
}
.side-list > row.apart { margin-top: 26px; }
.side-list > row:hover { background-color: color-mix(in srgb, %(frame_fg)s 12%%, transparent); }
.side-list > row:selected { background-color: %(panel)s; color: %(accent)s; font-weight: bold; }
.main-window.left:not(.flush) .side-list > row {
  margin-left: 12px;
  margin-right: 0;
  border-radius: 12px 0 0 12px;
}
.main-window.flush .side-list > row { margin: 2px 10px; border-radius: 10px; }
.main-window.flush .side-list > row.apart { margin-top: 26px; }
.people > row:selected { background-color: color-mix(in srgb, %(accent)s 22%%, %(card)s); color: %(fg)s; }
.page-title { margin: 10px 14px 4px; }
.brand { font-weight: bold; }
toggle-group.rounds > toggle { min-width: 24px; padding-left: 4px; padding-right: 4px; }
.me > button { padding: 3px 8px 3px 4px; border-radius: 99px; color: %(frame_fg)s; }

.pages > button:checked { background-color: %(fill)s; color: #ffffff; }

/* The keyboard map: filled, outlined or plain, so that it does not rest on colour alone. */
.mapkey { border-radius: 6px; border: 1px solid transparent; background: none; box-shadow: none; }
button.mapkey {
  min-width: 0;
  min-height: 40px;
  padding: 0;
  margin: 1.5px;
  font-size: 12px;
  font-weight: 600;
  color: %(fg)s;
}
.mapkey.swatch { min-width: 14px; min-height: 14px; border-radius: 4px; }
.mapkey.settled, button.mapkey.settled { background-color: %(fill)s; color: #ffffff; }
.mapkey.practising { background-color: color-mix(in srgb, %(accent)s 20%%, %(panel)s); border-color: %(accent)s; }
.mapkey.to-come { background-color: color-mix(in srgb, %(fg)s 11%%, %(panel)s); }
button.mapkey.off { opacity: .6; border-color: color-mix(in srgb, %(fg)s 25%%, transparent); }
button.mapkey:hover:not(.off) { filter: brightness(1.12); }
.main-window.narrow button.mapkey { min-height: 32px; margin: 1px; font-size: 10px; border-radius: 4px; }

button.theme { padding: 8px; }
button.theme:checked { box-shadow: inset 0 0 0 2px %(accent)s; }
"""

# Students' pictures: libadwaita gives each name one of fourteen gradients. These are flat instead, and keep to the
# neighbours of the theme's own accent colour, so that they go with it.
CSS += "".join(
    "avatar.color%d { background: oklch(from %%(accent)s %%(avatar)s calc(h + %d)); "
    "color: oklch(from %%(accent)s %%(avatar_fg)s calc(h + %d)); }\n" % (n, turn, turn)
    for n, turn in enumerate(range(-65, 66, 10), 1))
AVATARS = {True: dict(avatar="0.47 0.095", avatar_fg="0.95 0.03"),       # lightness and strength, if dark
           False: dict(avatar="0.87 0.065", avatar_fg="0.36 0.09")}

_provider = _chosen = _shown = None
_watchers = []


def _follow():
    """Make the system's theme one of GNOME's two, in the desktop's accent colour."""
    m = Adw.StyleManager.get_default()
    dark, accent = m.get_dark(), m.get_accent_color()
    to_hex = lambda c: "#%02x%02x%02x" % tuple(round(255 * v) for v in (c.red, c.green, c.blue))
    fill = to_hex(accent.to_rgba())
    THEMES["system"].update(THEMES["gnome-dark" if dark else "gnome-light"], name="Follow System",
                            accent=to_hex(accent.to_standalone_rgba(dark)), fill=fill)


def _system_changed(*_a):
    if _chosen == "system":
        apply(_chosen)
        for changed in _watchers:
            changed()


def watch(changed):
    """Call changed() whenever the desktop's colours change and the app is following them."""
    _watchers.append(changed)


THEMES["system"].update(THEMES["gnome-light"], name="Follow System")       # until there is a display to ask
current = THEMES[DEFAULT]


def known(name):
    """That name, if there is such a theme, or else the default one's."""
    return name if isinstance(name, str) and name in THEMES else DEFAULT


def apply(name):
    """Dress every window in the theme of that name, or the default one if there is none."""
    global current, _provider, _chosen, _shown
    _chosen = known(name)
    current = theme = THEMES[_chosen]
    manager = Adw.StyleManager.get_default()
    if _chosen == "system":
        manager.set_color_scheme(Adw.ColorScheme.DEFAULT)      # first, or it would tell what was forced before
        _follow()
    else:
        manager.set_color_scheme(Adw.ColorScheme.FORCE_DARK if theme["dark"] else Adw.ColorScheme.FORCE_LIGHT)
    if _shown == theme:
        return
    _shown = dict(theme)
    if not _provider:
        manager.connect("notify::dark", _system_changed)
        manager.connect("notify::accent-color", _system_changed)
        _provider = Gtk.CssProvider()
        _provider.connect("parsing-error", lambda _p, where, error: print(
            f"style.py: line {where.get_start_location().lines + 1}: {error.message}", file=sys.stderr))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), _provider,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    # on a strong colour the usual button would not stand out, so there it is pale
    strong = theme["frame_fg"] == "#ffffff"
    _provider.load_from_string(CSS % dict(theme, **AVATARS[theme["dark"]], deep_button=theme["panel" if strong else "fill"],
                                          deep_text=theme["accent"] if strong else "#ffffff"))
