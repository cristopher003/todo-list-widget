#!/usr/bin/env python3
"""TODO Widget - Wrapper for backward compatibility. Use 'python3 -m todo_widget' instead."""

import os
import sys

# If running as script, delegate to the package
if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from todo_widget.__main__ import main
    main()
    sys.exit(0)

# Legacy imports kept for old single-file compatibility
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('AyatanaAppIndicator3', '0.1')

from gi.repository import Gtk, Gdk, GLib, Pango
from gi.repository import AyatanaAppIndicator3 as AppIndicator3
import cairo
import json
import signal
import subprocess
from datetime import datetime, date, timedelta

# --- Data persistence ---

DATA_DIR = os.path.expanduser("~/.local/share/todo-widget")
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")

DEFAULT_WIDTH = 300
DEFAULT_HEIGHT = 500
MIN_WIDTH = 250
MIN_HEIGHT = 350

PRIORITIES = {
    "high":   {"label": "\u25cf", "order": 0},
    "medium": {"label": "\u25cf", "order": 1},
    "low":    {"label": "\u25cf", "order": 2},
    "none":   {"label": "\u25cb", "order": 3},
}

POMODORO_WORK = 25 * 60
POMODORO_BREAK = 5 * 60
POMODORO_LONG_BREAK = 15 * 60
DEFAULT_FOLDER = "General"

# --- Themes ---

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
        "menu_bg": "#282a36",
        "menu_text": "#f8f8f2",
        "menu_hover": "#44475a",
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
        "menu_bg": "#3b4252",
        "menu_text": "#d8dee9",
        "menu_hover": "#4c566a",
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


def get_theme():
    config = load_config()
    name = config.get("theme", "dracula")
    return THEMES.get(name, THEMES["dracula"])


def build_css(t):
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
menu {{
    background-color: {t['entry_bg']};
    color: {t['text']};
    border: 1px solid {t['entry_border']};
}}
menuitem {{
    color: {t['text']};
}}
menuitem:hover {{
    background-color: {t['btn_hover']};
}}
""".encode()


def format_due(due_str):
    if not due_str:
        return ""
    try:
        due = date.fromisoformat(due_str)
    except ValueError:
        return ""
    t = get_theme()
    today = date.today()
    diff = (due - today).days
    if diff < 0:
        return f"<span foreground='{t['due_overdue']}'>vencida ({-diff}d)</span>"
    elif diff == 0:
        return f"<span foreground='{t['due_today']}'>hoy</span>"
    elif diff == 1:
        return f"<span foreground='{t['due_tomorrow']}'>mañana</span>"
    elif diff <= 7:
        return f"<span foreground='{t['due_week']}'>{due.strftime('%a')}</span>"
    else:
        return f"<span foreground='{t['due_far']}'>{due.strftime('%d/%m')}</span>"


def load_tasks():
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(TASKS_FILE):
        return []
    try:
        with open(TASKS_FILE, "r") as f:
            tasks = json.load(f)
            for t in tasks:
                t.setdefault("priority", "none")
                t.setdefault("due", None)
                t.setdefault("created", datetime.now().isoformat())
                t.setdefault("completed_at", None)
                t.setdefault("folder", DEFAULT_FOLDER)
                t.setdefault("notes", "")
        return tasks
    except (json.JSONDecodeError, IOError):
        return []


def save_tasks(tasks):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = TASKS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(tasks, f, indent=2, ensure_ascii=False)
    os.replace(tmp, TASKS_FILE)


def load_config():
    if not os.path.exists(CONFIG_FILE):
        return {}
    try:
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {}


def save_config(config):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(config, f, indent=2)
    os.replace(tmp, CONFIG_FILE)


def notify(title, body):
    try:
        subprocess.Popen(
            ["notify-send", "-u", "critical", "-i", "alarm-timer", title, body],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
    except FileNotFoundError:
        pass


class PomodoroTimer:
    def __init__(self, on_tick, on_finish):
        self.on_tick = on_tick
        self.on_finish = on_finish
        self.remaining = 0
        self.is_work = True
        self.running = False
        self.cycles = 0
        self._timer_id = None

    def start_work(self):
        self.remaining = POMODORO_WORK
        self.is_work = True
        self.running = True
        self._schedule()

    def start_break(self):
        self.cycles += 1
        self.remaining = POMODORO_LONG_BREAK if self.cycles % 4 == 0 else POMODORO_BREAK
        self.is_work = False
        self.running = True
        self._schedule()

    def stop(self):
        self.running = False
        if self._timer_id:
            GLib.source_remove(self._timer_id)
            self._timer_id = None

    def reset(self):
        self.stop()
        self.remaining = 0
        self.cycles = 0

    def _schedule(self):
        if self._timer_id:
            GLib.source_remove(self._timer_id)
        self._timer_id = GLib.timeout_add(1000, self._tick)

    def _tick(self):
        if not self.running:
            return False
        self.remaining -= 1
        self.on_tick()
        if self.remaining <= 0:
            self.running = False
            self.on_finish()
            return False
        return True

    def format_time(self):
        m, s = divmod(max(0, self.remaining), 60)
        return f"{m:02d}:{s:02d}"


class TodoWidget(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)

        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_keep_above(True)
        self.set_title("TODO Widget")
        self.set_focus_on_map(False)
        self.set_accept_focus(True)
        self.stick()

        config = load_config()
        self.set_default_size(config.get("width", DEFAULT_WIDTH), config.get("height", DEFAULT_HEIGHT))
        self.set_size_request(MIN_WIDTH, MIN_HEIGHT)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.set_app_paintable(True)
        self.connect("draw", self.on_draw)
        self.connect("map-event", self._on_map)

        # CSS provider (will be reloaded on theme change)
        self._css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self._css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self._apply_theme()

        # State
        self._dragging = False
        self._drag_start_x = 0
        self._drag_start_y = 0
        self.tasks = load_tasks()
        self.filter_priority = "all"
        self.current_folder = config.get("current_folder", DEFAULT_FOLDER)
        self._folder_editing = False

        self.pomodoro = PomodoroTimer(
            on_tick=self._update_pomodoro_display,
            on_finish=self._on_pomodoro_finish
        )

        self._build_ui()
        self._position_window()

    def _apply_theme(self):
        t = get_theme()
        self._css_provider.load_from_data(build_css(t))
        self.queue_draw()

    def _change_theme(self, theme_id):
        config = load_config()
        config["theme"] = theme_id
        save_config(config)
        self._apply_theme()
        # Rebuild to refresh due date colors
        if hasattr(self, 'listbox'):
            self._rebuild_task_list()

    def _get_folders(self):
        folders = set(t.get("folder", DEFAULT_FOLDER) for t in self.tasks)
        folders.add(DEFAULT_FOLDER)
        config = load_config()
        for f in config.get("folders", []):
            folders.add(f)
        return sorted(folders)

    def on_draw(self, widget, cr):
        t = get_theme()
        cr.set_source_rgba(*t["bg"])
        cr.set_operator(cairo.OPERATOR_SOURCE)
        w, h = self.get_size()
        r = 12
        cr.new_sub_path()
        cr.arc(w - r, r, r, -0.5 * 3.14159, 0)
        cr.arc(w - r, h - r, r, 0, 0.5 * 3.14159)
        cr.arc(r, h - r, r, 0.5 * 3.14159, 3.14159)
        cr.arc(r, r, r, 3.14159, 1.5 * 3.14159)
        cr.close_path()
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)
        return False

    def _position_window(self):
        config = load_config()
        if "x" in config and "y" in config:
            self.move(config["x"], config["y"])
        else:
            display = Gdk.Display.get_default()
            monitor = display.get_primary_monitor() or display.get_monitor(0)
            geo = monitor.get_geometry()
            w, h = self.get_size()
            self.move(geo.x + geo.width - w - 20, geo.y + geo.height - h - 60)

    def _save_position(self):
        x, y = self.get_position()
        w, h = self.get_size()
        config = load_config()
        config.update({"x": x, "y": y, "width": w, "height": h})
        save_config(config)

    def _on_map(self, widget, event):
        GLib.timeout_add(500, self._recover_window)
        return False

    def _recover_window(self):
        if self.get_window():
            self.set_keep_above(True)
            self._position_window()
            config = load_config()
            self.resize(config.get("width", DEFAULT_WIDTH), config.get("height", DEFAULT_HEIGHT))
        return False

    def _on_resize_press(self, widget, event):
        if event.button == 1:
            self._resizing = True
            self._resize_start_x = int(event.x_root)
            self._resize_start_y = int(event.y_root)
            w, h = self.get_size()
            self._resize_start_w = w
            self._resize_start_h = h
            return True
        return False

    def _on_resize_motion(self, widget, event):
        if not getattr(self, '_resizing', False):
            return False
        dx = int(event.x_root) - self._resize_start_x
        dy = int(event.y_root) - self._resize_start_y
        new_w = max(MIN_WIDTH, self._resize_start_w + dx)
        new_h = max(MIN_HEIGHT, self._resize_start_h + dy)
        self.resize(new_w, new_h)
        return True

    def _on_resize_release(self, widget, event):
        if getattr(self, '_resizing', False):
            self._resizing = False
            self._save_position()
            return True
        return False

    # --- Build UI ---

    def _build_ui(self):
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        main_box.set_margin_start(12)
        main_box.set_margin_end(12)
        main_box.set_margin_top(10)
        main_box.set_margin_bottom(10)
        self.add(main_box)

        # Header
        header_event = Gtk.EventBox()
        header_event.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK |
            Gdk.EventMask.BUTTON_RELEASE_MASK |
            Gdk.EventMask.POINTER_MOTION_MASK
        )
        header_event.connect("button-press-event", self.on_header_press)
        header_event.connect("button-release-event", self.on_header_release)
        header_event.connect("motion-notify-event", self.on_header_motion)

        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        header_box.set_margin_bottom(4)
        header_box.set_margin_top(2)

        title = Gtk.Label(label="TODO")
        title.get_style_context().add_class("header-label")
        header_box.pack_start(title, False, False, 0)

        # Theme button
        theme_btn = Gtk.Button(label="\U0001f3a8")
        theme_btn.get_style_context().add_class("close-btn")
        theme_btn.set_relief(Gtk.ReliefStyle.NONE)
        theme_btn.set_tooltip_text("Cambiar tema")
        theme_btn.connect("clicked", self._show_theme_menu)
        header_box.pack_end(theme_btn, False, False, 0)

        close_btn = Gtk.Button(label="\u2715")
        close_btn.get_style_context().add_class("close-btn")
        close_btn.set_relief(Gtk.ReliefStyle.NONE)
        close_btn.connect("clicked", lambda b: self.hide())
        header_box.pack_end(close_btn, False, False, 0)

        header_event.add(header_box)
        main_box.pack_start(header_event, False, False, 0)

        # Stats
        stats_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        stats_box.set_margin_bottom(4)
        self.stats_label = Gtk.Label()
        self.stats_label.get_style_context().add_class("stats-label")
        stats_box.pack_start(self.stats_label, False, False, 0)
        main_box.pack_start(stats_box, False, False, 0)

        self.progress_bar = Gtk.ProgressBar()
        self.progress_bar.get_style_context().add_class("progress-bar")
        main_box.pack_start(self.progress_bar, False, False, 2)

        # Pomodoro
        pomo_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        pomo_box.set_margin_top(6)
        pomo_box.set_margin_bottom(4)
        pomo_box.pack_start(Gtk.Label(label="\U0001f345"), False, False, 0)

        self.pomo_time_label = Gtk.Label(label="25:00")
        self.pomo_time_label.get_style_context().add_class("pomodoro-label")
        self.pomo_time_label.get_style_context().add_class("pomodoro-idle")
        pomo_box.pack_start(self.pomo_time_label, False, False, 0)

        self.pomo_status_label = Gtk.Label()
        self.pomo_status_label.get_style_context().add_class("stats-label")
        pomo_box.pack_start(self.pomo_status_label, False, False, 4)

        for label, handler in [("\u25a0", self.on_pomo_stop), ("\u25b6", self.on_pomo_start)]:
            btn = Gtk.Button(label=label)
            btn.get_style_context().add_class("small-btn")
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.connect("clicked", handler)
            pomo_box.pack_end(btn, False, False, 0)

        self.pomo_cycles_label = Gtk.Label(label="")
        self.pomo_cycles_label.get_style_context().add_class("stats-label")
        pomo_box.pack_end(self.pomo_cycles_label, False, False, 4)
        main_box.pack_start(pomo_box, False, False, 0)

        main_box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2)

        # Folder tabs
        self.folder_scroll = Gtk.ScrolledWindow()
        self.folder_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        self.folder_scroll.set_min_content_height(32)
        self.folder_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.folder_box.set_margin_top(4)
        self.folder_box.set_margin_bottom(4)
        self.folder_scroll.add(self.folder_box)
        main_box.pack_start(self.folder_scroll, False, False, 0)
        self._rebuild_folder_tabs()

        # Filter buttons
        filter_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        filter_box.set_margin_bottom(2)
        self.filter_buttons = {}
        for fid, flabel in [("all", "Todas"), ("high", "\u25cf Alta"), ("medium", "\u25cf Media"), ("low", "\u25cf Baja")]:
            btn = Gtk.Button(label=flabel)
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.get_style_context().add_class("small-btn")
            if fid != "all":
                btn.get_style_context().add_class(f"priority-{fid}")
            if fid == "all":
                btn.get_style_context().add_class("filter-active")
            btn.connect("clicked", self.on_filter, fid)
            filter_box.pack_start(btn, False, False, 0)
            self.filter_buttons[fid] = btn
        main_box.pack_start(filter_box, False, False, 0)

        # Task list
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(100)
        scroll.set_vexpand(True)
        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        scroll.add(self.listbox)
        main_box.pack_start(scroll, True, True, 4)

        # Add task area
        add_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.priority_combo = Gtk.ComboBoxText()
        for pid, plbl in [("none", "\u25cb"), ("low", "\U0001f7e2"), ("medium", "\U0001f7e0"), ("high", "\U0001f534")]:
            self.priority_combo.append(pid, plbl)
        self.priority_combo.set_active(0)
        add_box.pack_start(self.priority_combo, False, False, 0)

        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text("Agregar tarea...")
        self.entry.connect("activate", self.on_add_task)
        add_box.pack_start(self.entry, True, True, 0)
        main_box.pack_start(add_box, False, False, 4)

        due_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        due_lbl = Gtk.Label(label="Fecha:")
        due_lbl.get_style_context().add_class("stats-label")
        due_box.pack_start(due_lbl, False, False, 0)
        self.due_entry = Gtk.Entry()
        self.due_entry.set_placeholder_text("hoy / mañana / dd/mm")
        self.due_entry.set_width_chars(18)
        due_box.pack_start(self.due_entry, True, True, 0)
        main_box.pack_start(due_box, False, False, 2)

        # Bottom
        bottom_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.remove_btn = Gtk.Button(label="Limpiar completadas")
        self.remove_btn.get_style_context().add_class("remove-btn")
        self.remove_btn.connect("clicked", self.on_remove_completed)
        bottom_box.pack_start(self.remove_btn, True, True, 0)

        resize_grip = Gtk.EventBox()
        resize_grip.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK |
            Gdk.EventMask.BUTTON_RELEASE_MASK |
            Gdk.EventMask.POINTER_MOTION_MASK
        )
        resize_grip.connect("button-press-event", self._on_resize_press)
        resize_grip.connect("motion-notify-event", self._on_resize_motion)
        resize_grip.connect("button-release-event", self._on_resize_release)
        grip_label = Gtk.Label(label="  ◢  ")
        grip_label.get_style_context().add_class("stats-label")
        grip_label.set_tooltip_text("Arrastra para redimensionar")
        resize_grip.add(grip_label)
        cursor = Gdk.Cursor.new_from_name(self.get_display(), "se-resize")
        resize_grip.connect("realize", lambda w: w.get_window().set_cursor(cursor))
        bottom_box.pack_end(resize_grip, False, False, 0)
        main_box.pack_start(bottom_box, False, False, 2)

        self._rebuild_task_list()
        self._update_stats()

    # --- Theme menu ---

    def _show_theme_menu(self, btn):
        menu = Gtk.Menu()
        current = load_config().get("theme", "dracula")
        for tid, tdata in THEMES.items():
            item = Gtk.MenuItem(label=f"{'> ' if tid == current else '   '}{tdata['name']}")
            item.connect("activate", lambda _, t=tid: self._change_theme(t))
            menu.append(item)
        menu.show_all()
        menu.popup_at_widget(btn, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    # --- Folders ---

    def _rebuild_folder_tabs(self):
        for child in self.folder_box.get_children():
            self.folder_box.remove(child)
        for fname in self._get_folders():
            count = sum(1 for t in self.tasks if t.get("folder", DEFAULT_FOLDER) == fname and not t["done"])
            btn = Gtk.Button(label=f"{fname} ({count})")
            btn.get_style_context().add_class("folder-btn")
            if fname == self.current_folder:
                btn.get_style_context().add_class("folder-active")
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.connect("clicked", self._on_folder_click, fname)
            btn.connect("button-press-event", self._on_folder_right_click, fname)
            self.folder_box.pack_start(btn, False, False, 0)
        add_btn = Gtk.Button(label="+")
        add_btn.get_style_context().add_class("folder-add-btn")
        add_btn.set_relief(Gtk.ReliefStyle.NONE)
        add_btn.set_tooltip_text("Nueva carpeta")
        add_btn.connect("clicked", self._on_add_folder)
        self.folder_box.pack_start(add_btn, False, False, 0)
        self.folder_box.show_all()

    def _on_folder_click(self, btn, folder_name):
        self.current_folder = folder_name
        config = load_config()
        config["current_folder"] = folder_name
        save_config(config)
        self._rebuild_folder_tabs()
        self._rebuild_task_list()

    def _on_folder_right_click(self, widget, event, folder_name):
        if event.button != 3:
            return False
        menu = Gtk.Menu()
        rename_item = Gtk.MenuItem(label="\u270f Renombrar")
        rename_item.connect("activate", self._rename_folder, folder_name)
        menu.append(rename_item)
        if folder_name != DEFAULT_FOLDER:
            del_item = Gtk.MenuItem(label="\U0001f5d1 Eliminar carpeta")
            del_item.connect("activate", self._delete_folder, folder_name)
            menu.append(del_item)
        menu.show_all()
        menu.popup_at_pointer(event)
        return True

    def _on_add_folder(self, btn):
        self._folder_editing = True
        for child in self.folder_box.get_children():
            if isinstance(child, Gtk.Button) and child.get_label() == "+":
                self.folder_box.remove(child)
                break
        entry = Gtk.Entry()
        entry.set_placeholder_text("Nombre...")
        entry.set_width_chars(10)
        entry.connect("activate", self._finish_add_folder)
        entry.connect("focus-out-event", self._on_folder_entry_focus_out)
        entry.connect("key-press-event", self._folder_entry_key)
        self.folder_box.pack_start(entry, False, False, 0)
        self.folder_box.show_all()
        entry.grab_focus()

    def _finish_add_folder(self, entry):
        if not self._folder_editing:
            return
        self._folder_editing = False
        name = entry.get_text().strip()
        if name:
            self.current_folder = name
            config = load_config()
            folders = config.get("folders", [])
            if name not in folders:
                folders.append(name)
            config["folders"] = folders
            config["current_folder"] = name
            save_config(config)
        self._rebuild_folder_tabs()
        self._rebuild_task_list()

    def _on_folder_entry_focus_out(self, entry, event):
        if self._folder_editing:
            self._folder_editing = False
            GLib.idle_add(self._rebuild_folder_tabs)
        return False

    def _folder_entry_key(self, entry, event):
        if event.keyval == Gdk.KEY_Escape:
            self._folder_editing = False
            self._rebuild_folder_tabs()
            return True
        return False

    def _rename_folder(self, item, old_name):
        self._folder_editing = True
        for child in self.folder_box.get_children():
            if isinstance(child, Gtk.Button) and child.get_label() and old_name in child.get_label():
                pos = list(self.folder_box.get_children()).index(child)
                self.folder_box.remove(child)
                entry = Gtk.Entry()
                entry.set_text(old_name)
                entry.set_width_chars(10)
                entry.connect("activate", self._finish_rename_folder, old_name)
                entry.connect("focus-out-event", self._on_folder_entry_focus_out)
                entry.connect("key-press-event", self._folder_entry_key)
                self.folder_box.pack_start(entry, False, False, 0)
                self.folder_box.reorder_child(entry, pos)
                self.folder_box.show_all()
                entry.grab_focus()
                entry.select_region(0, -1)
                return

    def _finish_rename_folder(self, entry, old_name):
        if not self._folder_editing:
            return
        self._folder_editing = False
        new_name = entry.get_text().strip()
        if new_name and new_name != old_name:
            for t in self.tasks:
                if t.get("folder", DEFAULT_FOLDER) == old_name:
                    t["folder"] = new_name
            save_tasks(self.tasks)
            if self.current_folder == old_name:
                self.current_folder = new_name
            config = load_config()
            folders = config.get("folders", [])
            if old_name in folders:
                folders[folders.index(old_name)] = new_name
            elif new_name not in folders:
                folders.append(new_name)
            config["folders"] = folders
            config["current_folder"] = self.current_folder
            save_config(config)
        self._rebuild_folder_tabs()
        self._rebuild_task_list()

    def _delete_folder(self, item, folder_name):
        for t in self.tasks:
            if t.get("folder", DEFAULT_FOLDER) == folder_name:
                t["folder"] = DEFAULT_FOLDER
        save_tasks(self.tasks)
        if self.current_folder == folder_name:
            self.current_folder = DEFAULT_FOLDER
        config = load_config()
        folders = config.get("folders", [])
        if folder_name in folders:
            folders.remove(folder_name)
        config["folders"] = folders
        config["current_folder"] = self.current_folder
        save_config(config)
        self._rebuild_folder_tabs()
        self._rebuild_task_list()

    # --- Task list ---

    def _sorted_tasks(self):
        def sort_key(t):
            return (1 if t["done"] else 0, PRIORITIES.get(t.get("priority", "none"), {}).get("order", 3), t.get("due") or "9999-99-99")
        return sorted(enumerate(self.tasks), key=lambda x: sort_key(x[1]))

    def _rebuild_task_list(self):
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        for real_index, task in self._sorted_tasks():
            if task.get("folder", DEFAULT_FOLDER) != self.current_folder:
                continue
            if self.filter_priority != "all" and task.get("priority", "none") != self.filter_priority:
                continue
            row = Gtk.ListBoxRow()
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            prio = task.get("priority", "none")
            prio_label = Gtk.Label(label=PRIORITIES[prio]["label"])
            prio_label.get_style_context().add_class(f"priority-{prio}")
            row_box.pack_start(prio_label, False, False, 2)
            check = Gtk.CheckButton(label=task["text"])
            check.set_active(task["done"])
            check.connect("toggled", self.on_task_toggled, real_index)
            self._apply_strikethrough(check, task["done"])
            row_box.pack_start(check, True, True, 0)
            due_text = format_due(task.get("due"))
            if due_text:
                due_lbl = Gtk.Label()
                due_lbl.set_markup(due_text)
                row_box.pack_end(due_lbl, False, False, 4)
            row.add(row_box)
            row.connect("button-press-event", self.on_task_click, real_index)
            self.listbox.add(row)
        self.listbox.show_all()
        self._update_stats()

    def _apply_strikethrough(self, check, done):
        label = check.get_child()
        if label is None:
            return
        attrs = Pango.AttrList()
        if done:
            attrs.insert(Pango.attr_strikethrough_new(True))
            attrs.insert(Pango.attr_foreground_new(0x8888, 0x8888, 0x8888))
        label.set_attributes(attrs)

    def _update_stats(self):
        folder_tasks = [t for t in self.tasks if t.get("folder", DEFAULT_FOLDER) == self.current_folder]
        total = len(folder_tasks)
        done = sum(1 for t in folder_tasks if t["done"])
        today_done = sum(1 for t in folder_tasks if t.get("completed_at") and t["completed_at"][:10] == date.today().isoformat())
        overdue = sum(1 for t in folder_tasks if not t["done"] and t.get("due") and t["due"] < date.today().isoformat())
        theme = get_theme()
        parts = [f"{done}/{total}"]
        if today_done:
            parts.append(f"{today_done} hoy")
        if overdue:
            parts.append(f"<span foreground='{theme['due_overdue']}'>{overdue} vencidas</span>")
        self.stats_label.set_markup("  ".join(parts))
        self.progress_bar.set_fraction(done / total if total > 0 else 0)
        self.remove_btn.set_sensitive(done > 0)
        self.remove_btn.set_opacity(0.7 if done > 0 else 0.3)

    # --- Task actions ---

    def on_task_toggled(self, check, index):
        if index < len(self.tasks):
            self.tasks[index]["done"] = check.get_active()
            self.tasks[index]["completed_at"] = datetime.now().isoformat() if check.get_active() else None
            self._apply_strikethrough(check, check.get_active())
            save_tasks(self.tasks)
            self._update_stats()
            self._rebuild_folder_tabs()

    def on_add_task(self, entry):
        text = entry.get_text().strip()
        if not text:
            return
        self.tasks.append({
            "text": text, "done": False,
            "priority": self.priority_combo.get_active_id() or "none",
            "due": self._parse_due(self.due_entry.get_text().strip()),
            "created": datetime.now().isoformat(),
            "completed_at": None,
            "folder": self.current_folder,
            "notes": "",
        })
        save_tasks(self.tasks)
        entry.set_text("")
        self.due_entry.set_text("")
        self.priority_combo.set_active(0)
        self._rebuild_task_list()
        self._rebuild_folder_tabs()

    def _parse_due(self, text):
        if not text:
            return None
        text = text.lower().strip()
        today = date.today()
        if text in ("hoy", "today"):
            return today.isoformat()
        if text in ("mañana", "manana", "tomorrow"):
            return (today + timedelta(days=1)).isoformat()
        days_es = {"lunes": 0, "martes": 1, "miercoles": 2, "miércoles": 2,
                   "jueves": 3, "viernes": 4, "sabado": 5, "sábado": 5, "domingo": 6}
        if text in days_es:
            diff = (days_es[text] - today.weekday()) % 7 or 7
            return (today + timedelta(days=diff)).isoformat()
        for fmt in ("%d/%m/%Y", "%d/%m", "%Y-%m-%d"):
            try:
                d = datetime.strptime(text, fmt).date()
                if fmt == "%d/%m":
                    d = d.replace(year=today.year)
                    if d < today:
                        d = d.replace(year=today.year + 1)
                return d.isoformat()
            except ValueError:
                continue
        return None

    def on_remove_completed(self, button):
        self.tasks = [t for t in self.tasks if not (t["done"] and t.get("folder", DEFAULT_FOLDER) == self.current_folder)]
        save_tasks(self.tasks)
        self._rebuild_task_list()
        self._rebuild_folder_tabs()

    def on_task_click(self, widget, event, index):
        if event.button == 1 and event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
            self._start_edit(index)
            return True
        if event.button == 3:
            self._show_task_menu(event, index)
            return True
        return False

    def _show_task_menu(self, event, index):
        menu = Gtk.Menu()
        edit_item = Gtk.MenuItem(label="\u270f Editar")
        edit_item.connect("activate", lambda _: self._start_edit(index))
        menu.append(edit_item)
        menu.append(Gtk.SeparatorMenuItem())
        prio_item = Gtk.MenuItem(label="Prioridad")
        prio_menu = Gtk.Menu()
        for pid, pinfo in [("high", "Alta"), ("medium", "Media"), ("low", "Baja"), ("none", "Sin prioridad")]:
            item = Gtk.MenuItem(label=f"{PRIORITIES[pid]['label']} {pinfo}")
            item.connect("activate", self._set_priority, index, pid)
            prio_menu.append(item)
        prio_item.set_submenu(prio_menu)
        menu.append(prio_item)
        folders = self._get_folders()
        if len(folders) > 1:
            move_item = Gtk.MenuItem(label="\U0001f4c1 Mover a carpeta")
            move_menu = Gtk.Menu()
            cur = self.tasks[index].get("folder", DEFAULT_FOLDER) if index < len(self.tasks) else ""
            for fname in folders:
                if fname != cur:
                    fitem = Gtk.MenuItem(label=fname)
                    fitem.connect("activate", self._move_to_folder, index, fname)
                    move_menu.append(fitem)
            move_item.set_submenu(move_menu)
            menu.append(move_item)
        for label, handler in [("Fecha: hoy", self._set_due_today), ("Fecha: mañana", self._set_due_tomorrow), ("Quitar fecha", self._clear_due)]:
            item = Gtk.MenuItem(label=label)
            item.connect("activate", handler, index)
            menu.append(item)
        menu.append(Gtk.SeparatorMenuItem())
        
        # Notes option
        notes_item = Gtk.MenuItem(label="Notas...")
        notes_item.connect("activate", self._edit_notes, index)
        menu.append(notes_item)
        menu.append(Gtk.SeparatorMenuItem())
        del_item = Gtk.MenuItem(label="\U0001f5d1 Eliminar")
        del_item.connect("activate", self._delete_task, index)
        menu.append(del_item)
        menu.show_all()
        menu.popup_at_pointer(event)

    def _start_edit(self, index):
        if index >= len(self.tasks):
            return
        task = self.tasks[index]
        for row in self.listbox.get_children():
            row_box = row.get_child()
            if row_box is None:
                continue
            for child in row_box.get_children():
                if isinstance(child, Gtk.CheckButton) and child.get_label() == task["text"]:
                    for c in row_box.get_children():
                        row_box.remove(c)
                    edit_entry = Gtk.Entry()
                    edit_entry.set_text(task["text"])
                    edit_entry.connect("activate", self._finish_edit, index)
                    edit_entry.connect("focus-out-event", lambda e, ev: GLib.idle_add(self._rebuild_task_list))
                    edit_entry.connect("key-press-event", lambda e, ev: self._rebuild_task_list() or True if ev.keyval == Gdk.KEY_Escape else False)
                    row_box.pack_start(edit_entry, True, True, 0)
                    row_box.show_all()
                    edit_entry.grab_focus()
                    edit_entry.select_region(0, -1)
                    return

    def _finish_edit(self, entry, index):
        new_text = entry.get_text().strip()
        if new_text and index < len(self.tasks):
            self.tasks[index]["text"] = new_text
            save_tasks(self.tasks)
        self._rebuild_task_list()

    def _set_priority(self, item, index, priority):
        if index < len(self.tasks):
            self.tasks[index]["priority"] = priority
            save_tasks(self.tasks)
            self._rebuild_task_list()

    def _move_to_folder(self, item, index, fname):
        if index < len(self.tasks):
            self.tasks[index]["folder"] = fname
            save_tasks(self.tasks)
            self._rebuild_task_list()
            self._rebuild_folder_tabs()

    def _set_due_today(self, item, index):
        if index < len(self.tasks):
            self.tasks[index]["due"] = date.today().isoformat()
            save_tasks(self.tasks)
            self._rebuild_task_list()

    def _set_due_tomorrow(self, item, index):
        if index < len(self.tasks):
            self.tasks[index]["due"] = (date.today() + timedelta(days=1)).isoformat()
            save_tasks(self.tasks)
            self._rebuild_task_list()

    def _clear_due(self, item, index):
        if index < len(self.tasks):
            self.tasks[index]["due"] = None
            save_tasks(self.tasks)
            self._rebuild_task_list()

    def _edit_notes(self, item, index):
         """Edit notes for a task via a simple dialog."""
         if index >= len(self.tasks):
             return

         task = self.tasks[index]
         current_notes = task.get("notes", "")

         dialog = Gtk.Dialog(
             title=f"Notas: {task['text'][:30]}{'...' if len(task['text']) > 30 else ''}",
             transient_for=self,
             flags=0,
         )
         dialog.add_buttons(
             Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
             Gtk.STOCK_SAVE, Gtk.ResponseType.OK,
         )
         dialog.set_default_size(400, 300)

         textview = Gtk.TextView()
         textview.set_wrap_mode(Gtk.WrapMode.WORD)
         textbuffer = textview.get_buffer()
         textbuffer.set_text(current_notes, -1)

         box = dialog.get_content_area()
         box.add(Gtk.Label(label="Notas adicionales (opcional):"))
         box.add(textview)
         box.show_all()

         respuesta = dialog.run()
         if respuesta == Gtk.ResponseType.OK:
             start, end = textbuffer.get_bounds()
             new_notes = textbuffer.get_text(start, end, False).strip()
             task["notes"] = new_notes
             save_tasks(self.tasks)

         dialog.destroy()

     # --- Filters ---

    def on_filter(self, btn, filter_id):
        self.filter_priority = filter_id
        for fid, fbtn in self.filter_buttons.items():
            ctx = fbtn.get_style_context()
            if fid == filter_id:
                ctx.add_class("filter-active")
            else:
                ctx.remove_class("filter-active")
        self._rebuild_task_list()

    # --- Pomodoro ---

    def on_pomo_start(self, btn):
        if not self.pomodoro.running:
            self.pomodoro.start_work()
            self._update_pomodoro_display()
            notify("Pomodoro", "Tiempo de enfocarse (25 min)")

    def on_pomo_stop(self, btn):
        self.pomodoro.reset()
        self.pomo_time_label.set_text("25:00")
        ctx = self.pomo_time_label.get_style_context()
        ctx.remove_class("pomodoro-work")
        ctx.remove_class("pomodoro-break")
        ctx.add_class("pomodoro-idle")
        self.pomo_status_label.set_text("")
        self.pomo_cycles_label.set_text("")

    def _update_pomodoro_display(self):
        self.pomo_time_label.set_text(self.pomodoro.format_time())
        ctx = self.pomo_time_label.get_style_context()
        ctx.remove_class("pomodoro-work")
        ctx.remove_class("pomodoro-break")
        ctx.remove_class("pomodoro-idle")
        if self.pomodoro.is_work:
            ctx.add_class("pomodoro-work")
            self.pomo_status_label.set_text("enfocado")
        else:
            ctx.add_class("pomodoro-break")
            self.pomo_status_label.set_text("descanso")
        if self.pomodoro.cycles > 0:
            self.pomo_cycles_label.set_text(f"#{self.pomodoro.cycles}")

    def _on_pomodoro_finish(self):
        if self.pomodoro.is_work:
            notify("Pomodoro", "Buen trabajo! Tiempo de descanso.")
            self.pomodoro.start_break()
        else:
            notify("Pomodoro", "Descanso terminado. A trabajar!")
            self.pomodoro.start_work()
        self._update_pomodoro_display()

    # --- Drag ---

    def on_header_press(self, widget, event):
        if event.button == 1:
            self._dragging = True
            self._drag_start_x = event.x_root
            self._drag_start_y = event.y_root
            self._win_start_x, self._win_start_y = self.get_position()
            return True
        return False

    def on_header_release(self, widget, event):
        if self._dragging:
            self._dragging = False
            self._save_position()
        return False

    def on_header_motion(self, widget, event):
        if self._dragging:
            self.move(
                self._win_start_x + int(event.x_root - self._drag_start_x),
                self._win_start_y + int(event.y_root - self._drag_start_y)
            )
            return True
        return False


class TrayIndicator:
    def __init__(self, widget):
        self.widget = widget
        self.indicator = AppIndicator3.Indicator.new(
            "todo-widget", "view-list-symbolic",
            AppIndicator3.IndicatorCategory.APPLICATION_STATUS
        )
        self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
        self.menu = Gtk.Menu()
        for label, handler in [
            ("Mostrar / Ocultar", self.on_toggle),
            ("Agregar tarea...", self.on_focus_add),
        ]:
            item = Gtk.MenuItem(label=label)
            item.connect("activate", handler)
            self.menu.append(item)
        self.menu.append(Gtk.SeparatorMenuItem())
        item_pomo = Gtk.MenuItem(label="Iniciar Pomodoro")
        item_pomo.connect("activate", self.on_pomo)
        self.menu.append(item_pomo)
        self.menu.append(Gtk.SeparatorMenuItem())
        item_quit = Gtk.MenuItem(label="Salir")
        item_quit.connect("activate", lambda _: Gtk.main_quit())
        self.menu.append(item_quit)
        self.menu.show_all()
        self.indicator.set_menu(self.menu)

    def on_toggle(self, item):
        if self.widget.get_visible():
            self.widget.hide()
        else:
            self.widget.show_all()

    def on_focus_add(self, item):
        if not self.widget.get_visible():
            self.widget.show_all()
        self.widget.entry.grab_focus()

    def on_pomo(self, item):
        if not self.widget.get_visible():
            self.widget.show_all()
        self.widget.on_pomo_start(None)


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    if os.environ.get("GDK_BACKEND") != "x11":
        env = {**os.environ, "GDK_BACKEND": "x11"}
        exe = os.path.abspath(sys.argv[0])
        if getattr(sys, 'frozen', False):
            os.execvpe(exe, [exe], env)
        else:
            os.execvpe("python3", ["python3", exe], env)
    widget = TodoWidget()
    tray = TrayIndicator(widget)
    widget.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
