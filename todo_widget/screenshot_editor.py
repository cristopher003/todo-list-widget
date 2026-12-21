"""Screenshot editor window and capture controller.

The editor is a normal decorated window. It does not use dialog.run() and it
does not inherit the 300px always-on-top task widget geometry.
"""

from __future__ import annotations

import os
from typing import Callable, List, Optional, Sequence, Tuple

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

from .constants import (
    SCREENSHOT_EDITOR_HEIGHT,
    SCREENSHOT_EDITOR_WIDTH,
    SCREENSHOT_HIDE_MAX_WAIT_MS,
    SCREENSHOT_HIDE_MS,
)
from .notify import notify
from .screenshot import (
    HIGHLIGHT_COLOR,
    MARKUP_COLOR,
    Raster,
    capture_needs_permission_notice,
    capture_root_png,
    crop_is_usable,
    default_capture_path,
    default_screenshot_dir,
    hide_windows,
    restore_windows,
    run_off_gtk,
    session_is_wayland,
    set_portal_parent_window,
    set_portal_timeout,
    wayland_permission_notice,
    windows_still_mapped,
)

PORTAL_FIRST_TIMEOUT_S = 20
PORTAL_RETRY_TIMEOUT_S = 90

Point = Tuple[float, float]


class ScreenshotEditor(Gtk.Window):
    TOOL_CROP = "crop"
    TOOL_RECT = "rect"
    TOOL_FREEHAND = "freehand"
    TOOL_HIGHLIGHT = "highlight"

    def __init__(self, raster: Raster, source_path: Optional[str] = None, output_dir: Optional[str] = None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._raster = raster.copy()
        self._source_path = source_path
        self._output_dir = output_dir or default_screenshot_dir()
        self._tool = self.TOOL_CROP
        self._drag_start: Optional[Tuple[int, int]] = None
        self._drag_now: Optional[Tuple[int, int]] = None
        self._stroke: List[Tuple[int, int]] = []
        self._scale = 1.0
        self._offset = (0.0, 0.0)
        self._saving = False
        self.last_saved_path: Optional[str] = None

        self.set_title("Captura de pantalla")
        self.set_wmclass("todo-widget-screenshot", "TODO Widget Screenshot")
        self.set_decorated(True)
        self.set_keep_above(True)
        self._keep_above = True
        self.set_skip_taskbar_hint(False)
        # DIALOG stacks with the task widget, which also uses a dialog hint.
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_accept_focus(True)
        self.set_focus_on_map(True)
        self.set_default_size(SCREENSHOT_EDITOR_WIDTH, SCREENSHOT_EDITOR_HEIGHT)
        self.set_size_request(640, 420)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("key-press-event", self._on_key_press)
        self.connect("delete-event", self._on_delete)

        self._build_ui()
        self._update_status()

    def raster(self) -> Raster:
        return self._raster

    def current_tool(self) -> str:
        return self._tool

    def set_tool(self, tool: str) -> None:
        self._tool = tool
        mapping = {
            self.TOOL_CROP: self._btn_crop,
            self.TOOL_RECT: self._btn_rect,
            self.TOOL_FREEHAND: self._btn_free,
            self.TOOL_HIGHLIGHT: self._btn_highlight,
        }
        button = mapping.get(tool)
        if button is not None and not button.get_active():
            button.set_active(True)
        self._canvas.queue_draw()

    def apply_crop(self, x0: int, y0: int, x1: int, y1: int) -> bool:
        if not crop_is_usable(x0, y0, x1, y1):
            self._status.set_text("El recorte es demasiado pequeño.")
            return False
        left = min(x0, x1)
        top = min(y0, y1)
        width = abs(x1 - x0) + 1
        height = abs(y1 - y0) + 1
        self._raster = self._raster.crop(left, top, width, height)
        self._clear_drag()
        self._canvas.queue_draw()
        self._update_status()
        return True

    def add_rectangle(self, x0: int, y0: int, x1: int, y1: int) -> None:
        self._raster.draw_rectangle(x0, y0, x1, y1, MARKUP_COLOR)
        self._canvas.queue_draw()
        self._update_status()

    def add_highlight(self, x0: int, y0: int, x1: int, y1: int) -> None:
        self._raster.draw_highlight_rect(x0, y0, x1, y1, HIGHLIGHT_COLOR)
        self._canvas.queue_draw()
        self._update_status()

    def add_freehand(self, points: Sequence[Tuple[int, int]], highlight: bool = False) -> None:
        color = HIGHLIGHT_COLOR if highlight else MARKUP_COLOR
        self._raster.draw_freehand(points, color=color, highlight=highlight)
        self._canvas.queue_draw()
        self._update_status()

    def save_png(self, path: Optional[str] = None, on_saved: Optional[Callable] = None) -> None:
        dest = path or default_capture_path(self._output_dir)
        raster = self._raster.copy()
        self._saving = True
        self._status.set_text("Guardando PNG…")

        def work():
            return raster.save_png(dest)

        def done(result, error):
            self._saving = False
            if error:
                self._status.set_text(f"No se pudo guardar: {error}")
            else:
                self.last_saved_path = result
                self._status.set_text(f"Guardado: {result}")
            if on_saved:
                on_saved(result, error)

        run_off_gtk(work, done)

    def save_png_sync(self, path: str) -> str:
        """Test helper: write the current raster on the caller thread."""
        saved = self._raster.save_png(path)
        self.last_saved_path = saved
        return saved

    def copy_current_image(self) -> None:
        """Copy the raster currently shown, including crop and markup."""
        pixbuf = self._raster.to_pixbuf()
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_image(pixbuf)
        clipboard.store()
        self._status.set_text(
            f"Imagen copiada  ·  {self._raster.width}×{self._raster.height}"
        )

    def present_front(self) -> None:
        self.show_all()
        self.deiconify()
        self.set_keep_above(True)
        self.present()
        gdk_window = self.get_window()
        if gdk_window is not None:
            gdk_window.raise_()
            gdk_window.focus(Gdk.CURRENT_TIME)
        self.grab_focus()

    def _build_ui(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.set_margin_start(10)
        root.set_margin_end(10)
        root.set_margin_top(10)
        root.set_margin_bottom(10)
        self.add(root)

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        root.pack_start(toolbar, False, False, 0)

        self._btn_crop = self._tool_button("Recortar", self.TOOL_CROP, True)
        self._btn_rect = self._tool_button("Rectángulo", self.TOOL_RECT, False)
        self._btn_free = self._tool_button("Trazo", self.TOOL_FREEHAND, False)
        self._btn_highlight = self._tool_button("Resaltar", self.TOOL_HIGHLIGHT, False)
        for button in (self._btn_crop, self._btn_rect, self._btn_free, self._btn_highlight):
            toolbar.pack_start(button, False, False, 0)

        save_btn = Gtk.Button(label="Guardar PNG")
        save_btn.connect("clicked", lambda *_: self.save_png())
        toolbar.pack_end(save_btn, False, False, 0)

        save_as_btn = Gtk.Button(label="Guardar como…")
        save_as_btn.connect("clicked", self._on_save_as)
        toolbar.pack_end(save_as_btn, False, False, 0)

        copy_btn = Gtk.Button(label="Copiar")
        copy_btn.set_tooltip_text("Copiar la imagen visible (Ctrl+C)")
        copy_btn.connect("clicked", lambda *_: self.copy_current_image())
        toolbar.pack_end(copy_btn, False, False, 0)
        self._copy_btn = copy_btn

        frame = Gtk.Frame()
        root.pack_start(frame, True, True, 0)
        self._canvas = Gtk.DrawingArea()
        self._canvas.set_hexpand(True)
        self._canvas.set_vexpand(True)
        self._canvas.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        self._canvas.connect("draw", self._on_draw)
        self._canvas.connect("button-press-event", self._on_press)
        self._canvas.connect("button-release-event", self._on_release)
        self._canvas.connect("motion-notify-event", self._on_motion)
        frame.add(self._canvas)

        self._status = Gtk.Label(xalign=0)
        self._status.set_line_wrap(True)
        root.pack_start(self._status, False, False, 0)

    def _tool_button(self, label: str, tool: str, active: bool) -> Gtk.ToggleButton:
        button = Gtk.ToggleButton(label=label)
        button.set_active(active)
        button.connect("toggled", self._on_tool_toggled, tool)
        return button

    def _on_tool_toggled(self, button, tool: str) -> None:
        if not button.get_active():
            if self._tool == tool:
                button.set_active(True)
            return
        self._tool = tool
        for other, other_tool in (
            (self._btn_crop, self.TOOL_CROP),
            (self._btn_rect, self.TOOL_RECT),
            (self._btn_free, self.TOOL_FREEHAND),
            (self._btn_highlight, self.TOOL_HIGHLIGHT),
        ):
            if other_tool != tool and other.get_active():
                other.set_active(False)
        self._clear_drag()
        self._canvas.queue_draw()

    def _on_draw(self, _widget, cr) -> bool:
        alloc = self._canvas.get_allocation()
        cr.set_source_rgb(0.12, 0.12, 0.14)
        cr.paint()
        pixbuf = self._raster.to_pixbuf()
        scale = min(alloc.width / self._raster.width, alloc.height / self._raster.height, 1.0)
        draw_w = max(1, int(self._raster.width * scale))
        draw_h = max(1, int(self._raster.height * scale))
        ox = (alloc.width - draw_w) / 2
        oy = (alloc.height - draw_h) / 2
        self._scale = scale
        self._offset = (ox, oy)
        scaled = pixbuf.scale_simple(draw_w, draw_h, 2)  # BILINEAR
        Gdk.cairo_set_source_pixbuf(cr, scaled, ox, oy)
        cr.paint()

        if self._drag_start and self._drag_now and self._tool != self.TOOL_FREEHAND:
            x0, y0 = self._image_to_view(*self._drag_start)
            x1, y1 = self._image_to_view(*self._drag_now)
            cr.set_line_width(2)
            if self._tool == self.TOOL_HIGHLIGHT:
                cr.set_source_rgba(1.0, 0.84, 0.0, 0.35)
                cr.rectangle(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
                cr.fill()
            elif self._tool == self.TOOL_CROP:
                cr.set_source_rgba(0.3, 0.7, 1.0, 0.9)
                cr.rectangle(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
                cr.stroke()
            else:
                cr.set_source_rgba(0.86, 0.16, 0.16, 0.95)
                cr.rectangle(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
                cr.stroke()
        elif self._stroke and self._tool == self.TOOL_FREEHAND:
            cr.set_source_rgba(0.86, 0.16, 0.16, 0.95)
            cr.set_line_width(2)
            first = True
            for point in self._stroke:
                vx, vy = self._image_to_view(*point)
                if first:
                    cr.move_to(vx, vy)
                    first = False
                else:
                    cr.line_to(vx, vy)
            cr.stroke()
        return False

    def _on_press(self, _widget, event) -> bool:
        if event.button != 1:
            return False
        point = self._view_to_image(event.x, event.y)
        if point is None:
            return True
        self._drag_start = point
        self._drag_now = point
        self._stroke = [point]
        self._canvas.queue_draw()
        return True

    def _on_motion(self, _widget, event) -> bool:
        if self._drag_start is None:
            return False
        point = self._view_to_image(event.x, event.y)
        if point is None:
            return True
        self._drag_now = point
        if self._tool == self.TOOL_FREEHAND:
            if not self._stroke or self._stroke[-1] != point:
                self._stroke.append(point)
        self._canvas.queue_draw()
        return True

    def _on_release(self, _widget, event) -> bool:
        if event.button != 1 or self._drag_start is None:
            return False
        point = self._view_to_image(event.x, event.y) or self._drag_now or self._drag_start
        x0, y0 = self._drag_start
        x1, y1 = point
        if self._tool == self.TOOL_CROP:
            self.apply_crop(x0, y0, x1, y1)
        elif self._tool == self.TOOL_RECT:
            self.add_rectangle(x0, y0, x1, y1)
        elif self._tool == self.TOOL_HIGHLIGHT:
            self.add_highlight(x0, y0, x1, y1)
        elif self._tool == self.TOOL_FREEHAND:
            if point and (not self._stroke or self._stroke[-1] != point):
                self._stroke.append(point)
            self.add_freehand(self._stroke)
        self._clear_drag()
        self._canvas.queue_draw()
        return True

    def _view_to_image(self, vx: float, vy: float) -> Optional[Tuple[int, int]]:
        if self._scale <= 0:
            return None
        ox, oy = self._offset
        x = int((vx - ox) / self._scale)
        y = int((vy - oy) / self._scale)
        if x < 0 or y < 0 or x >= self._raster.width or y >= self._raster.height:
            x = max(0, min(self._raster.width - 1, x))
            y = max(0, min(self._raster.height - 1, y))
        return x, y

    def _image_to_view(self, x: int, y: int) -> Tuple[float, float]:
        ox, oy = self._offset
        return ox + x * self._scale, oy + y * self._scale

    def _clear_drag(self) -> None:
        self._drag_start = None
        self._drag_now = None
        self._stroke = []

    def _update_status(self) -> None:
        tool_label = {
            self.TOOL_CROP: "Recortar: arrastra un rectángulo",
            self.TOOL_RECT: "Rectángulo: arrastra para marcar",
            self.TOOL_FREEHAND: "Trazo: dibuja a mano alzada",
            self.TOOL_HIGHLIGHT: "Resaltar: arrastra un área",
        }[self._tool]
        origin = self._source_path or "captura"
        self._status.set_text(
            f"Captura lista  ·  {self._raster.width}×{self._raster.height}  ·  "
            f"{tool_label}  ·  {origin}  ·  Ctrl+C copia"
        )

    def _on_save_as(self, *_args) -> None:
        chooser = Gtk.FileChooserDialog(
            title="Guardar captura",
            transient_for=self,
            action=Gtk.FileChooserAction.SAVE,
        )
        chooser.add_buttons(
            "Cancelar", Gtk.ResponseType.CANCEL,
            "Guardar", Gtk.ResponseType.OK,
        )
        chooser.set_do_overwrite_confirmation(True)
        chooser.set_current_folder(self._output_dir)
        chooser.set_current_name(os.path.basename(default_capture_path(self._output_dir)))
        chooser.connect("response", self._on_save_as_response)
        chooser.show()

    def _on_save_as_response(self, chooser, response) -> None:
        path = chooser.get_filename() if response == Gtk.ResponseType.OK else None
        chooser.destroy()
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        self.save_png(path)

    def _on_key_press(self, _widget, event) -> bool:
        ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        if ctrl and event.keyval in (Gdk.KEY_c, Gdk.KEY_C):
            self.copy_current_image()
            return True
        if event.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        return False

    def _on_delete(self, *_args) -> bool:
        return False


class ScreenshotController:
    """Hide overlay windows, capture off-thread, restore, then open the editor."""

    def __init__(
        self,
        windows_to_hide: Callable[[], Sequence],
        output_dir: Optional[str] = None,
        theme_apply: Optional[Callable] = None,
        on_editor_shown: Optional[Callable] = None,
        on_editor_hidden: Optional[Callable] = None,
    ):
        self._windows_to_hide = windows_to_hide
        self._output_dir = output_dir or default_screenshot_dir()
        self._theme_apply = theme_apply
        self._on_editor_shown = on_editor_shown
        self._on_editor_hidden = on_editor_hidden
        self._busy = False
        self._hidden_state = []
        self._editor: Optional[ScreenshotEditor] = None
        self.last_capture_path: Optional[str] = None
        self.last_error: Optional[str] = None
        self.capture_thread_name: Optional[str] = None
        self._hide_waited_ms = 0
        self._capture_attempt = 0
        self._skip_hide = False

    def editor(self) -> Optional[ScreenshotEditor]:
        return self._editor

    def busy(self) -> bool:
        return self._busy

    def start(self) -> None:
        if self._busy:
            return
        self._busy = True
        self.last_error = None
        self._capture_attempt = 0
        self._skip_hide = False
        if capture_needs_permission_notice():
            notify(
                "Captura de pantalla",
                wayland_permission_notice(),
                urgency="normal",
            )
            set_portal_timeout(PORTAL_FIRST_TIMEOUT_S)
        else:
            set_portal_timeout(PORTAL_RETRY_TIMEOUT_S)
        self._prepare_portal_parent()
        if self._editor is not None:
            try:
                self._editor.hide()
            except Exception:
                pass
        windows = list(self._windows_to_hide() or [])
        if self._editor is not None and self._editor not in windows:
            windows.append(self._editor)
        self._hidden_state = hide_windows(windows)
        self._flush_gtk()
        display = Gdk.Display.get_default()
        if display is not None:
            display.sync()
        self._hide_waited_ms = 0
        GLib.timeout_add(40, self._wait_hidden_then_capture)

    def _flush_gtk(self) -> None:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)

    def _wait_hidden_then_capture(self):
        self._flush_gtk()
        display = Gdk.Display.get_default()
        if display is not None:
            display.sync()
        still_mapped = windows_still_mapped(self._hidden_state)
        if still_mapped and self._hide_waited_ms < SCREENSHOT_HIDE_MAX_WAIT_MS:
            self._hide_waited_ms += 40
            GLib.timeout_add(40, self._wait_hidden_then_capture)
            return False
        GLib.timeout_add(SCREENSHOT_HIDE_MS, self._begin_capture)
        return False

    def _prepare_portal_parent(self) -> None:
        parent = ""
        for window in list(self._windows_to_hide() or []):
            parent = _x11_parent_window(window)
            if parent:
                break
        if not parent and self._editor is not None:
            parent = _x11_parent_window(self._editor)
        set_portal_parent_window(parent)

    def _begin_capture(self):
        dest = default_capture_path(self._output_dir)
        self._prepare_portal_parent()

        def work():
            self.capture_thread_name = __import__("threading").current_thread().name
            path = capture_root_png(dest)
            raster = Raster.load_png(path)
            return path, raster

        run_off_gtk(work, self._on_captured)
        return False

    def _on_captured(self, payload, error) -> None:
        restore_windows(self._hidden_state)
        self._hidden_state = []
        if error and self._capture_attempt == 0 and _should_retry_desktop_capture(error):
            self._capture_attempt = 1
            self.last_error = str(error)
            notify(
                "Captura de pantalla",
                wayland_permission_notice(),
                urgency="normal",
            )
            set_portal_timeout(PORTAL_RETRY_TIMEOUT_S)
            self._busy = True
            self._skip_hide = True
            GLib.timeout_add(400, self._begin_capture)
            return
        self._busy = False
        self._skip_hide = False
        if error:
            self.last_error = str(error)
            notify("No se pudo capturar", self.last_error, urgency="critical")
            return
        path, raster = payload
        self.last_capture_path = path
        if self._theme_apply:
            self._theme_apply()
        if self._editor is not None:
            self._editor.destroy()
        self._editor = ScreenshotEditor(raster, source_path=path, output_dir=self._output_dir)
        self._editor.connect("destroy", self._on_editor_destroy)
        if self._on_editor_shown:
            self._on_editor_shown()
        self._editor.present_front()
        GLib.timeout_add(120, self._raise_editor)
        GLib.timeout_add(650, self._raise_editor)
        notify(
            "Captura lista",
            f"{raster.width}×{raster.height}  ·  {path}",
            urgency="normal",
        )

    def _on_editor_destroy(self, *_args):
        if self._on_editor_hidden:
            self._on_editor_hidden()

    def _raise_editor(self):
        editor = self._editor
        if editor is None:
            return False
        try:
            if editor.get_visible():
                editor.present_front()
        except Exception:
            pass
        return False

    def shutdown(self) -> None:
        if self._hidden_state:
            restore_windows(self._hidden_state)
            self._hidden_state = []
        if self._editor is not None:
            self._editor.destroy()
            self._editor = None
        self._busy = False
        self._skip_hide = False


def _x11_parent_window(window) -> str:
    if window is None:
        return ""
    try:
        gdk_window = window.get_window()
    except Exception:
        return ""
    if gdk_window is None:
        return ""
    xid = None
    if hasattr(gdk_window, "get_xid"):
        try:
            xid = int(gdk_window.get_xid())
        except Exception:
            xid = None
    if xid:
        return f"x11:{xid:x}"
    return ""


def _should_retry_desktop_capture(error) -> bool:
    text = str(error or "")
    if session_is_wayland():
        return True
    needles = ("BadMatch", "XGetImage", "portal", "Wayland", "Xwayland")
    return any(needle.lower() in text.lower() for needle in needles)
