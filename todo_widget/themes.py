"""Theme definitions and CSS management."""

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk

THEMES = {
    "dracula": {
        "name": "Dracula",
        "bg": (0.12, 0.12, 0.14, 0.90),
        "text": "#e0e0e0",
        "text_dim": "#cccccc",
        "muted": "#6272a4",
        "accent": "#bd93f9",
        "folder": "#8be9fd",
        "high": "#ff5555",
        "medium": "#ffb86c",
        "low": "#50fa7b",
        "none": "#666666",
        "due_overdue": "#ff5555",
        "due_today": "#ffb86c",
        "due_tomorrow": "#f1fa8c",
        "due_week": "#8be9fd",
        "due_far": "#6272a4",
        "entry_bg": "rgba(255,255,255,0.08)",
        "entry_border": "rgba(255,255,255,0.15)",
        "btn_bg": "rgba(255,255,255,0.1)",
        "btn_border": "rgba(255,255,255,0.15)",
        "btn_hover": "rgba(255,255,255,0.18)",
        "row_hover": "rgba(255,255,255,0.05)",
        "close_hover": "#ff5555",
    },
    "nord": {
        "name": "Nord",
        "bg": (0.18, 0.20, 0.25, 0.92),
        "text": "#d8dee9",
        "text_dim": "#b0b8c8",
        "muted": "#4c566a",
        "accent": "#88c0d0",
        "folder": "#88c0d0",
        "high": "#bf616a",
        "medium": "#d08770",
        "low": "#a3be8c",
        "none": "#4c566a",
        "due_overdue": "#bf616a",
        "due_today": "#d08770",
        "due_tomorrow": "#ebcb8b",
        "due_week": "#88c0d0",
        "due_far": "#4c566a",
        "entry_bg": "rgba(216,222,233,0.06)",
        "entry_border": "rgba(216,222,233,0.12)",
        "btn_bg": "rgba(216,222,233,0.08)",
        "btn_border": "rgba(216,222,233,0.12)",
        "btn_hover": "rgba(216,222,233,0.15)",
        "row_hover": "rgba(216,222,233,0.04)",
        "close_hover": "#bf616a",
    },
    "monokai": {
        "name": "Monokai",
        "bg": (0.15, 0.16, 0.13, 0.92),
        "text": "#f8f8f2",
        "text_dim": "#c0c0b0",
        "muted": "#75715e",
        "accent": "#ae81ff",
        "folder": "#66d9ef",
        "high": "#f92672",
        "medium": "#fd971f",
        "low": "#a6e22e",
        "none": "#75715e",
        "due_overdue": "#f92672",
        "due_today": "#fd971f",
        "due_tomorrow": "#e6db74",
        "due_week": "#66d9ef",
        "due_far": "#75715e",
        "entry_bg": "rgba(248,248,242,0.06)",
        "entry_border": "rgba(248,248,242,0.12)",
        "btn_bg": "rgba(248,248,242,0.08)",
        "btn_border": "rgba(248,248,242,0.12)",
        "btn_hover": "rgba(248,248,242,0.16)",
        "row_hover": "rgba(248,248,242,0.04)",
        "close_hover": "#f92672",
    },
    "gruvbox": {
        "name": "Gruvbox",
        "bg": (0.16, 0.15, 0.13, 0.92),
        "text": "#ebdbb2",
        "text_dim": "#bdae93",
        "muted": "#665c54",
        "accent": "#d3869b",
        "folder": "#83a598",
        "high": "#fb4934",
        "medium": "#fe8019",
        "low": "#b8bb26",
        "none": "#665c54",
        "due_overdue": "#fb4934",
        "due_today": "#fe8019",
        "due_tomorrow": "#fabd2f",
        "due_week": "#83a598",
        "due_far": "#665c54",
        "entry_bg": "rgba(235,219,178,0.06)",
        "entry_border": "rgba(235,219,178,0.12)",
        "btn_bg": "rgba(235,219,178,0.08)",
        "btn_border": "rgba(235,219,178,0.12)",
        "btn_hover": "rgba(235,219,178,0.16)",
        "row_hover": "rgba(235,219,178,0.04)",
        "close_hover": "#fb4934",
    },
    "solarized": {
        "name": "Solarized Dark",
        "bg": (0.0, 0.17, 0.21, 0.92),
        "text": "#839496",
        "text_dim": "#657b83",
        "muted": "#586e75",
        "accent": "#6c71c4",
        "folder": "#2aa198",
        "high": "#dc322f",
        "medium": "#cb4b16",
        "low": "#859900",
        "none": "#586e75",
        "due_overdue": "#dc322f",
        "due_today": "#cb4b16",
        "due_tomorrow": "#b58900",
        "due_week": "#2aa198",
        "due_far": "#586e75",
        "entry_bg": "rgba(131,148,150,0.06)",
        "entry_border": "rgba(131,148,150,0.12)",
        "btn_bg": "rgba(131,148,150,0.08)",
        "btn_border": "rgba(131,148,150,0.12)",
        "btn_hover": "rgba(131,148,150,0.16)",
        "row_hover": "rgba(131,148,150,0.04)",
        "close_hover": "#dc322f",
    },
    "catppuccin": {
        "name": "Catppuccin",
        "bg": (0.12, 0.12, 0.18, 0.92),
        "text": "#cdd6f4",
        "text_dim": "#a6adc8",
        "muted": "#585b70",
        "accent": "#cba6f7",
        "folder": "#89dceb",
        "high": "#f38ba8",
        "medium": "#fab387",
        "low": "#a6e3a1",
        "none": "#585b70",
        "due_overdue": "#f38ba8",
        "due_today": "#fab387",
        "due_tomorrow": "#f9e2af",
        "due_week": "#89dceb",
        "due_far": "#585b70",
        "entry_bg": "rgba(205,214,244,0.06)",
        "entry_border": "rgba(205,214,244,0.12)",
        "btn_bg": "rgba(205,214,244,0.08)",
        "btn_border": "rgba(205,214,244,0.12)",
        "btn_hover": "rgba(205,214,244,0.16)",
        "row_hover": "rgba(205,214,244,0.04)",
        "close_hover": "#f38ba8",
    },
    "light": {
        "name": "Claro",
        "bg": (0.96, 0.96, 0.97, 0.94),
        "text": "#333333",
        "text_dim": "#555555",
        "muted": "#999999",
        "accent": "#6366f1",
        "folder": "#0891b2",
        "high": "#dc2626",
        "medium": "#ea580c",
        "low": "#16a34a",
        "none": "#999999",
        "due_overdue": "#dc2626",
        "due_today": "#ea580c",
        "due_tomorrow": "#ca8a04",
        "due_week": "#0891b2",
        "due_far": "#999999",
        "entry_bg": "rgba(0,0,0,0.04)",
        "entry_border": "rgba(0,0,0,0.12)",
        "btn_bg": "rgba(0,0,0,0.05)",
        "btn_border": "rgba(0,0,0,0.10)",
        "btn_hover": "rgba(0,0,0,0.10)",
        "row_hover": "rgba(0,0,0,0.03)",
        "close_hover": "#dc2626",
    },
}


def build_css(t: dict) -> bytes:
    return f"""
* {{ font-family: Sans; font-size: 13px; }}
window {{ background-color: transparent; }}
label {{ color: {t['text']}; }}
checkbutton label {{ color: {t['text_dim']}; }}
entry {{
    background: {t['entry_bg']};
    border: 1px solid {t['entry_border']};
    color: {t['text']};
    border-radius: 4px;
    padding: 6px;
}}
combobox button {{
    background: {t['entry_bg']};
    border: 1px solid {t['entry_border']};
    color: {t['text']};
    border-radius: 4px;
    padding: 2px 4px;
}}
button {{
    background: {t['btn_bg']};
    border: 1px solid {t['btn_border']};
    color: {t['muted']};
    border-radius: 4px;
    padding: 4px 8px;
}}
button:hover {{ background: {t['btn_hover']}; }}
.header-label {{ font-size: 15px; font-weight: bold; color: {t['text']}; }}
.close-btn {{
    background: transparent; border: none;
    color: {t['muted']}; padding: 2px 6px;
    min-width: 0; min-height: 0;
}}
.close-btn:hover {{ color: {t['close_hover']}; }}
.remove-btn {{ font-size: 11px; color: {t['muted']}; padding: 2px 6px; }}
.stats-label {{ font-size: 11px; color: {t['muted']}; }}
.pomodoro-label {{ font-size: 12px; font-weight: bold; }}
.small-btn {{
    font-size: 11px; padding: 2px 8px;
    min-width: 0; min-height: 0; border-radius: 10px;
}}
.pomodoro-work {{ color: {t['high']}; }}
.pomodoro-break {{ color: {t['low']}; }}
.pomodoro-idle {{ color: {t['muted']}; }}
.priority-high {{ color: {t['high']}; }}
.priority-medium {{ color: {t['medium']}; }}
.priority-low {{ color: {t['low']}; }}
.priority-none {{ color: {t['none']}; }}
.filter-active {{ background: {t['btn_hover']}; color: {t['text']}; }}
.folder-btn {{
    font-size: 11px; padding: 3px 10px;
    min-width: 0; min-height: 0; border-radius: 12px;
    color: {t['folder']}; border: 1px solid {t['entry_border']};
    background: transparent;
}}
.folder-btn:hover {{ background: {t['row_hover']}; }}
.folder-active {{
    background: {t['btn_hover']};
    color: {t['text']};
    border: 1px solid {t['folder']};
}}
.folder-add-btn {{
    font-size: 11px; padding: 3px 8px;
    min-width: 0; min-height: 0; border-radius: 12px;
    color: {t['muted']}; border: 1px dashed {t['entry_border']};
    background: transparent;
}}
.folder-add-btn:hover {{ color: {t['folder']}; }}
.progress-bar {{ background: {t['row_hover']}; border-radius: 3px; min-height: 4px; }}
.progress-bar trough {{ background: {t['row_hover']}; border-radius: 3px; min-height: 4px; }}
.progress-bar progress {{ background: {t['accent']}; border-radius: 3px; min-height: 4px; }}
list {{ background-color: transparent; }}
row {{ background-color: transparent; padding: 1px 0; }}
row:hover {{ background-color: {t['row_hover']}; }}
scrolledwindow {{ background-color: transparent; }}
.theme-item {{ padding: 4px 12px; }}
.theme-active {{ font-weight: bold; }}
.notif-bell {{ font-size: 14px; }}
.notif-section-title {{ font-weight: bold; font-size: 12px; color: {t['text']}; }}
.notif-switch-label {{ font-size: 12px; color: {t['text_dim']}; }}
.stats-label {{ font-size: 12px; color: {t['text_dim']}; }}
row:selected {{ background-color: {t['btn_hover']}; border-left: 3px solid {t['accent']}; }}
row:selected:hover {{ background-color: {t['btn_hover']}; }}
.folder-today {{ color: {t['accent']}; border-color: {t['accent']}; font-weight: bold; }}
.folder-today.folder-active {{ background: {t['btn_hover']}; color: {t['accent']}; border-color: {t['accent']}; }}
.note-indicator {{ font-size: 10px; color: {t['muted']}; padding: 0 2px; }}
.note-list-title {{ font-size: 12px; color: {t['text']}; }}
.note-list-folder {{ font-size: 10px; color: {t['muted']}; }}
.remove-btn {{
    font-size: 11px; color: {t['muted']};
    background: transparent;
    border: 1px dashed {t['entry_border']};
    border-radius: 4px; padding: 3px 8px;
}}
.remove-btn:hover {{ color: {t['text']}; background: {t['row_hover']}; }}
.notes-editor textview {{
    background: {t['entry_bg']};
    color: {t['text']};
    border-radius: 4px;
    padding: 4px;
}}
""".encode()


class ThemeManager:
    def __init__(self, config_store):
        self._config = config_store
        self._css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self._css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    @property
    def current(self) -> dict:
        name = self._config.get("theme", "dracula")
        return THEMES.get(name, THEMES["dracula"])

    def apply(self):
        self._css_provider.load_from_data(build_css(self.current))

    def change(self, theme_id: str):
        self._config.set("theme", theme_id)
        self.apply()
