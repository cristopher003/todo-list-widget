"""Entry point for TODO Widget."""

import os
import signal
import sys

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib

from .constants import CONFIG_FILE, TASKS_FILE
from .persistence import ConfigStore, TaskStore
from .themes import ThemeManager
from .window import TodoWidget
from .fab import FloatingIcon
from .tray import TrayIndicator


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    if os.environ.get("GDK_BACKEND") != "x11":
        env = {**os.environ, "GDK_BACKEND": "x11"}
        if getattr(sys, 'frozen', False):
            exe = os.path.abspath(sys.argv[0])
            os.execvpe(exe, [exe], env)
        else:
            os.execvpe("python3", ["python3", "-m", "todo_widget"], env)

    GLib.set_prgname("todo-widget")
    GLib.set_application_name("TODO Widget")

    config = ConfigStore(CONFIG_FILE)
    tasks = TaskStore(TASKS_FILE)
    theme = ThemeManager(config)

    def show_widget():
        fab.hide()
        widget.show_all()

    def hide_widget():
        widget.save_position()
        widget.hide()
        fab.update_badge()
        fab.position_window()
        fab.show_all()

    fab = FloatingIcon(config, theme, tasks, on_click=show_widget)
    widget = TodoWidget(config, tasks, theme, on_minimize=hide_widget)
    TrayIndicator(widget, on_show=show_widget, on_hide=hide_widget)
    widget.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
