"""The look of the app: a coloured window with the page set into it, in a choice of themes."""
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk

# frame: the window, top and bottom, and its text. panel: the page set into it. glow: light in the
# panel's corners. accent: marks and coloured text. fill, fill2: buttons, which carry white text.
THEMES = {
    "midnight": dict(name="Midnight", dark=True, frame="#2f3a66", frame2="#26305a", frame_fg="#dfe6fb",
                     panel="#171d33", fg="#e8ecfa", card="#212945", glow="#1f2949", glow2="#1c2542",
                     accent="#8ab4ff", fill="#4a66e0", fill2="#4a66e0"),
    "ocean": dict(name="Ocean", dark=True, frame="#12485a", frame2="#0c3040", frame_fg="#d5eef5",
                  panel="#08171f", fg="#e4f3f7", card="#10262f", glow="#0d5560", glow2="#0f3560",
                  accent="#2dd4bf", fill="#0e7490", fill2="#1d5fbf"),
    "plum": dict(name="Plum", dark=True, frame="#48225c", frame2="#321844", frame_fg="#f1dff8",
                 panel="#180e20", fg="#f6ecfa", card="#281834", glow="#5a1f58", glow2="#38206a",
                 accent="#f0a0f5", fill="#a21caf", fill2="#7c3aed"),
    "meadow": dict(name="Meadow", dark=False, frame="#7364d8", frame2="#5443b4", frame_fg="#ffffff",
                   panel="#eef9d8", fg="#25301c", card="#fbfff2", glow="#d2f09a", glow2="#dcf3b4",
                   accent="#4a3bb0", fill="#5b4ac2", fill2="#5b4ac2"),
    "sky": dict(name="Sky", dark=False, frame="#c9dafa", frame2="#afc6f1", frame_fg="#1e2a4a",
                panel="#f5f8ff", fg="#1e2540", card="#ffffff", glow="#d9e8ff", glow2="#e6e0ff",
                accent="#1d4fc4", fill="#2f5fdc", fill2="#2f5fdc"),
}
DEFAULT = "midnight"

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
.content-panel {
  margin: 10px;
  border-radius: 14px;
  color: %(fg)s;
  background-color: %(panel)s;
  background-image:
    radial-gradient(circle at 25%% 0%%, %(glow)s, %(glow)s00 45%%),
    radial-gradient(circle at 25%% 100%%, %(glow2)s, %(glow2)s00 45%%);
}
.content-panel.beside { margin-right: 0; }
.main-window.narrow .content-panel { margin: 6px; }

.main-window .card, .main-window list.boxed-list {
  box-shadow: 0 0 0 1px color-mix(in srgb, %(accent)s 18%%, transparent), 0 4px 14px rgb(0 0 0 / 12%%);
}
.main-window button.pill.suggested-action {
  background-image: linear-gradient(to right, %(fill2)s, %(fill)s);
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
.page-title { margin: 10px 14px 4px; }
.brand { font-weight: bold; }

button.theme { padding: 8px; }
button.theme:checked { box-shadow: inset 0 0 0 2px %(accent)s; }
"""

current = THEMES[DEFAULT]
_provider = None


def apply(name):
    """Dress every window in the theme of that name, or the first one if there is none."""
    global current, _provider
    theme = THEMES.get(name) if isinstance(name, str) else None
    theme = theme or THEMES[DEFAULT]
    if _provider and theme is current:
        return
    current = theme
    if not _provider:
        _provider = Gtk.CssProvider()
        _provider.connect("parsing-error", lambda _p, where, error: print(
            f"style.py: line {where.get_start_location().lines + 1}: {error.message}", file=sys.stderr))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), _provider,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    Adw.StyleManager.get_default().set_color_scheme(
        Adw.ColorScheme.FORCE_DARK if theme["dark"] else Adw.ColorScheme.FORCE_LIGHT)
    _provider.load_from_string(CSS % theme)
