"""Entry point for TODO Widget."""

import fcntl
import os
import signal
import sys
import time

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib

from .constants import (
    CONFIG_FILE, TASKS_FILE, DATA_DIR, FILE_INDEX_DB, IPC_SOCKET,
    FILE_SEARCH_HOTKEY_LABEL, SCREENSHOT_HOTKEY_LABEL, CLIPBOARD_HOTKEY_LABEL,
)
from .persistence import ConfigStore, TaskStore
from .themes import ThemeManager
from .window import TodoWidget
from .fab import FloatingIcon
from .tray import TrayIndicator
from .search_window import FileSearchController
from .screenshot_editor import ScreenshotController
from .clipboard_history import ClipboardHistoryController
from .clipboard_store import default_clipboard_dir
from .hotkey import GlobalHotkey, ControlMask, Mod1Mask
from .ipc import CommandServer, send_command

_INSTANCE_LOCK_FD = None


def _acquire_instance_lock():
    """Return True if this process owns the single-instance lock."""
    global _INSTANCE_LOCK_FD
    os.makedirs(DATA_DIR, exist_ok=True)
    lock_path = os.path.join(DATA_DIR, "todo-widget.lock")
    fd = open(lock_path, "w")
    try:
        fcntl.flock(fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        fd.close()
        return False
    fd.write(str(os.getpid()))
    fd.flush()
    _INSTANCE_LOCK_FD = fd
    return True


def _want_search(argv=None) -> bool:
    args = sys.argv[1:] if argv is None else argv
    return "--search" in args


def _want_screenshot(argv=None) -> bool:
    args = sys.argv[1:] if argv is None else argv
    return "--screenshot" in args


def _want_clipboard(argv=None) -> bool:
    args = sys.argv[1:] if argv is None else argv
    return "--clipboard" in args


def _relaunch_with_x11():
    env = {**os.environ, "GDK_BACKEND": "x11"}
    extra = sys.argv[1:]
    if getattr(sys, 'frozen', False):
        exe = os.path.abspath(sys.argv[0])
        os.execvpe(exe, [exe, *extra], env)
    os.execvpe("python3", ["python3", "-m", "todo_widget", *extra], env)


def _notify_running_instance(command: str) -> bool:
    for _ in range(10):
        if send_command(IPC_SOCKET, command):
            return True
        time.sleep(0.1)
    return False


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    if os.environ.get("GDK_BACKEND") != "x11":
        _relaunch_with_x11()

    want_search = _want_search()
    want_screenshot = _want_screenshot()
    want_clipboard = _want_clipboard()

    if not _acquire_instance_lock():
        if want_clipboard:
            if not _notify_running_instance("clipboard"):
                print(
                    "TODO Widget ya está en ejecución, pero no se pudo abrir el historial.",
                    file=sys.stderr,
                )
                sys.exit(1)
            sys.exit(0)
        if want_screenshot:
            if not _notify_running_instance("screenshot"):
                print(
                    "TODO Widget ya está en ejecución, pero no se pudo iniciar la captura.",
                    file=sys.stderr,
                )
                sys.exit(1)
            sys.exit(0)
        if want_search:
            if not _notify_running_instance("search"):
                print(
                    "TODO Widget ya está en ejecución, pero no se pudo abrir la búsqueda.",
                    file=sys.stderr,
                )
                sys.exit(1)
            sys.exit(0)
        print("TODO Widget ya está en ejecución.", file=sys.stderr)
        sys.exit(0)

    GLib.set_prgname("todo-widget")
    GLib.set_application_name("TODO Widget")

    config = ConfigStore(CONFIG_FILE)
    tasks = TaskStore(TASKS_FILE)
    theme = ThemeManager(config)

    search = FileSearchController(FILE_INDEX_DB, theme_apply=theme.apply)
    clipboard = ClipboardHistoryController(
        default_clipboard_dir(), theme_apply=theme.apply,
    )

    screenshot = None

    def show_widget():
        fab.hide()
        widget.show()

    def hide_widget():
        widget.save_position()
        widget.hide()
        fab.update_badge()
        fab.position_window()
        fab.show_all()

    def open_search():
        show_widget()
        theme.apply()
        widget.enter_file_search_mode()

    def overlay_windows():
        windows = [widget, fab]
        editor = screenshot.editor() if screenshot is not None else None
        if editor is not None:
            windows.append(editor)
        return windows

    def open_screenshot():
        screenshot.start()

    def open_clipboard():
        show_widget()
        theme.apply()
        widget.enter_clipboard_mode()

    fab = FloatingIcon(config, theme, tasks, on_click=show_widget)
    def screenshot_editor_visible():
        editor = screenshot.editor() if screenshot is not None else None
        return bool(editor is not None and editor.get_visible())

    widget = TodoWidget(
        config, tasks, theme,
        on_minimize=hide_widget,
        on_file_search=open_search,
        on_screenshot=open_screenshot,
        on_clipboard=open_clipboard,
        search_controller=search,
        clipboard_controller=clipboard,
        screenshot_editor_visible=screenshot_editor_visible,
    )
    def on_editor_shown():
        # Keep the always-on-top widget from covering the capture editor.
        widget.set_keep_above(False)
        editor = screenshot.editor() if screenshot is not None else None
        if editor is not None:
            editor.set_transient_for(widget)
            editor.present_front()

    def on_editor_hidden():
        if widget.get_visible():
            widget.set_keep_above(True)

    screenshot = ScreenshotController(
        overlay_windows,
        theme_apply=theme.apply,
        on_editor_shown=on_editor_shown,
        on_editor_hidden=on_editor_hidden,
    )
    TrayIndicator(
        widget, on_show=show_widget, on_hide=hide_widget,
        on_search=open_search, on_screenshot=open_screenshot,
        on_clipboard=open_clipboard,
    )
    widget.show_all()
    search.start()
    clipboard.start()

    hotkey = GlobalHotkey(open_search)
    hotkey_ok = hotkey.start()
    widget.set_file_search_hotkey_ok(hotkey_ok)
    if hotkey_ok:
        print(f"Búsqueda de archivos: {FILE_SEARCH_HOTKEY_LABEL}", file=sys.stderr)
    else:
        reason = hotkey.error or "no se pudo registrar"
        print(
            "Búsqueda de archivos: atajo global no disponible "
            f"({reason}). Ábrela con el botón 🔍, Ctrl+Shift+F o la bandeja.",
            file=sys.stderr,
        )

    shot_hotkey = GlobalHotkey(
        open_screenshot, keysym_name="s", modifiers=ControlMask | Mod1Mask,
    )
    shot_hotkey_ok = shot_hotkey.start()
    widget.set_screenshot_hotkey_ok(shot_hotkey_ok)
    if shot_hotkey_ok:
        print(f"Captura de pantalla: {SCREENSHOT_HOTKEY_LABEL}", file=sys.stderr)
    else:
        reason = shot_hotkey.error or "no se pudo registrar"
        print(
            "Captura de pantalla: atajo global no disponible "
            f"({reason}). Ábrela con el botón 📷, Ctrl+Shift+S o la bandeja.",
            file=sys.stderr,
        )

    clip_hotkey = GlobalHotkey(
        open_clipboard, keysym_name="v", modifiers=ControlMask | Mod1Mask,
    )
    clip_hotkey_ok = clip_hotkey.start()
    widget.set_clipboard_hotkey_ok(clip_hotkey_ok)
    if clip_hotkey_ok:
        print(f"Historial del portapapeles: {CLIPBOARD_HOTKEY_LABEL}", file=sys.stderr)
    else:
        reason = clip_hotkey.error or "no se pudo registrar"
        print(
            "Historial del portapapeles: atajo global no disponible "
            f"({reason}). Ábrelo con el botón 📋, Ctrl+Shift+H o la bandeja.",
            file=sys.stderr,
        )

    def on_ipc(command):
        if command == "search":
            open_search()
        elif command == "screenshot":
            open_screenshot()
        elif command == "clipboard":
            open_clipboard()
        elif command == "show":
            show_widget()

    ipc = CommandServer(IPC_SOCKET, on_ipc)
    ipc.start()

    if want_search:
        GLib.idle_add(open_search)
    if want_screenshot:
        GLib.idle_add(open_screenshot)
    if want_clipboard:
        GLib.idle_add(open_clipboard)

    Gtk.main()
    ipc.stop()
    hotkey.stop()
    shot_hotkey.stop()
    clip_hotkey.stop()
    clipboard.shutdown()
    screenshot.shutdown()
    search.shutdown()
    widget._flush_all_saves()


if __name__ == "__main__":
    main()
