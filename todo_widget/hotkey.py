"""Global shortcut via X11 XGrabKey.

This session is Ubuntu GNOME on X11. The grab is process-local and does not
need extra Python packages: libX11 is loaded with ctypes.
"""

from __future__ import annotations

import ctypes
import os
from typing import Callable, Optional

from gi.repository import GLib


KeyPress = 2
KeyPressMask = 1 << 0
ShiftMask = 1 << 0
LockMask = 1 << 1
ControlMask = 1 << 2
Mod1Mask = 1 << 3  # Alt
Mod2Mask = 1 << 4  # NumLock on most X11 setups
Mod4Mask = 1 << 6
GrabModeAsync = 1

_IGNORED_MODS = (
    0,
    LockMask,
    Mod2Mask,
    LockMask | Mod2Mask,
)


class _XKeyEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("window", ctypes.c_ulong),
        ("root", ctypes.c_ulong),
        ("subwindow", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("x_root", ctypes.c_int),
        ("y_root", ctypes.c_int),
        ("state", ctypes.c_uint),
        ("keycode", ctypes.c_uint),
        ("same_screen", ctypes.c_int),
    ]


class _XEvent(ctypes.Union):
    _fields_ = [
        ("type", ctypes.c_int),
        ("xkey", _XKeyEvent),
        ("pad", ctypes.c_long * 24),
    ]


class GlobalHotkey:
    """Grab one key combination for the lifetime of the process."""

    def __init__(
        self,
        callback: Callable[[], None],
        keysym_name: str = "space",
        modifiers: int = ControlMask | Mod1Mask,
    ):
        self._callback = callback
        self._keysym_name = keysym_name
        self._modifiers = modifiers
        self._x11 = None
        self._display = None
        self._root = None
        self._keycode = None
        self._watch_id = None
        self._grabbed_mods = []
        self.active = False
        self.error = None

    def start(self) -> bool:
        if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" and not os.environ.get("DISPLAY"):
            self.error = "La sesión Wayland no permite este atajo X11."
            return False
        if not os.environ.get("DISPLAY"):
            self.error = "No hay DISPLAY X11 para registrar el atajo."
            return False
        try:
            self._x11 = ctypes.cdll.LoadLibrary("libX11.so.6")
        except OSError as exc:
            self.error = f"No se pudo cargar libX11: {exc}"
            return False

        self._bind_x11()
        display_name = os.environ.get("DISPLAY", "").encode()
        self._display = self._x11.XOpenDisplay(display_name)
        if not self._display:
            self.error = "No se pudo abrir la pantalla X11."
            return False

        self._root = self._x11.XDefaultRootWindow(self._display)
        keysym = self._x11.XStringToKeysym(self._keysym_name.encode())
        if not keysym:
            self.error = f"Tecla desconocida: {self._keysym_name}"
            self._close_display()
            return False
        self._keycode = int(self._x11.XKeysymToKeycode(self._display, keysym))
        if not self._keycode:
            self.error = "No hay código de tecla para el atajo."
            self._close_display()
            return False

        errors = []

        handler_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)

        @handler_type
        def _handler(_dpy, _event):
            errors.append(1)
            return 0

        # Keep the ctypes callback alive for the duration of the grab attempt.
        self._error_handler = _handler
        previous = self._x11.XSetErrorHandler(_handler)
        try:
            for extra in _IGNORED_MODS:
                mods = self._modifiers | extra
                self._x11.XGrabKey(
                    self._display,
                    self._keycode,
                    mods,
                    self._root,
                    True,
                    GrabModeAsync,
                    GrabModeAsync,
                )
                self._grabbed_mods.append(mods)
            self._x11.XSync(self._display, False)
        finally:
            self._x11.XSetErrorHandler(previous)
            self._error_handler = None

        if errors:
            self.stop()
            self.error = "El atajo global ya está ocupado o el servidor X lo rechazó."
            return False

        fd = int(self._x11.XConnectionNumber(self._display))
        self._watch_id = GLib.io_add_watch(fd, GLib.IO_IN, self._on_x_event)
        self.active = True
        self.error = None
        return True

    def stop(self) -> None:
        if self._watch_id is not None:
            GLib.source_remove(self._watch_id)
            self._watch_id = None
        if self._display and self._x11 and self._keycode is not None:
            for mods in self._grabbed_mods:
                self._x11.XUngrabKey(self._display, self._keycode, mods, self._root)
            self._x11.XSync(self._display, False)
        self._grabbed_mods = []
        self._close_display()
        self.active = False

    def _close_display(self) -> None:
        if self._display and self._x11:
            self._x11.XCloseDisplay(self._display)
        self._display = None

    def _bind_x11(self) -> None:
        x11 = self._x11
        Display = ctypes.c_void_p
        Window = ctypes.c_ulong
        x11.XOpenDisplay.restype = Display
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XDefaultRootWindow.restype = Window
        x11.XDefaultRootWindow.argtypes = [Display]
        x11.XStringToKeysym.restype = ctypes.c_ulong
        x11.XStringToKeysym.argtypes = [ctypes.c_char_p]
        x11.XKeysymToKeycode.restype = ctypes.c_int
        x11.XKeysymToKeycode.argtypes = [Display, ctypes.c_ulong]
        x11.XGrabKey.argtypes = [
            Display, ctypes.c_int, ctypes.c_uint, Window,
            ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ]
        x11.XUngrabKey.argtypes = [Display, ctypes.c_int, ctypes.c_uint, Window]
        x11.XSync.argtypes = [Display, ctypes.c_int]
        x11.XCloseDisplay.argtypes = [Display]
        x11.XConnectionNumber.restype = ctypes.c_int
        x11.XConnectionNumber.argtypes = [Display]
        x11.XPending.restype = ctypes.c_int
        x11.XPending.argtypes = [Display]
        x11.XNextEvent.argtypes = [Display, ctypes.c_void_p]
        x11.XSetErrorHandler.restype = ctypes.c_void_p
        x11.XSetErrorHandler.argtypes = [ctypes.c_void_p]

    def _on_x_event(self, _fd, _condition):
        if not self._display:
            return False
        event = _XEvent()
        while self._x11.XPending(self._display):
            self._x11.XNextEvent(self._display, ctypes.byref(event))
            if event.type != KeyPress:
                continue
            key = event.xkey
            if int(key.keycode) != int(self._keycode):
                continue
            state = int(key.state) & ~(LockMask | Mod2Mask)
            wanted = self._modifiers
            if (state & wanted) == wanted:
                GLib.idle_add(self._fire)
        return True

    def _fire(self):
        try:
            self._callback()
        except Exception:
            pass
        return False
