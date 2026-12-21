"""Screenshot capture, raster edits, and editor. Isolated output only."""

import os
import tempfile
import threading
import time

import pytest

from todo_widget.constants import (
    CONFIG_FILE,
    FILE_SEARCH_HOTKEY_LABEL,
    NOTES_FILE,
    SCREENSHOT_HOTKEY_LABEL,
    TASKS_FILE,
)
from todo_widget.screenshot import (
    HIGHLIGHT_COLOR,
    MARKUP_COLOR,
    Raster,
    ScreenshotError,
    capture_root_png,
    capture_root_raster,
    capture_screen_raster,
    capture_tiles,
    capture_wayland_raster,
    crop_is_usable,
    hide_windows,
    monitor_capture_rects,
    restore_windows,
    run_off_gtk,
    session_is_wayland,
    wayland_permission_notice,
    windows_still_mapped,
)
import todo_widget.screenshot as screenshot_mod


REAL_TODO_FILES = (TASKS_FILE, NOTES_FILE, CONFIG_FILE)


def _snapshot_real_todo():
    snap = {}
    for path in REAL_TODO_FILES:
        if os.path.exists(path):
            with open(path, "rb") as fh:
                snap[path] = fh.read()
        else:
            snap[path] = None
    return snap


def _assert_real_todo_untouched(snap):
    for path, before in snap.items():
        if before is None:
            assert not os.path.exists(path)
            continue
        with open(path, "rb") as fh:
            assert fh.read() == before


@pytest.fixture
def isolated_dir():
    snap = _snapshot_real_todo()
    tmp = tempfile.TemporaryDirectory(prefix="todo-screenshot-")
    yield tmp.name
    tmp.cleanup()
    _assert_real_todo_untouched(snap)


def _blank(width=80, height=50, color=(240, 240, 240)):
    raster = Raster(width, height)
    raster.fill(color)
    return raster


def test_hotkey_does_not_reuse_file_search_combo():
    assert SCREENSHOT_HOTKEY_LABEL != FILE_SEARCH_HOTKEY_LABEL
    assert FILE_SEARCH_HOTKEY_LABEL == "Ctrl+Alt+Espacio"
    assert SCREENSHOT_HOTKEY_LABEL == "Ctrl+Alt+S"


def test_crop_reduces_size_and_keeps_pixels(isolated_dir):
    raster = _blank(40, 30, (10, 20, 30))
    raster.set_pixel(12, 8, (1, 2, 3))
    cropped = raster.crop(10, 6, 8, 7)
    assert cropped.width == 8
    assert cropped.height == 7
    assert cropped.pixel(2, 2) == (1, 2, 3)
    path = os.path.join(isolated_dir, "crop.png")
    cropped.save_png(path)
    loaded = Raster.load_png(path)
    assert loaded.width == 8
    assert loaded.height == 7
    assert loaded.pixel(2, 2) == (1, 2, 3)


def test_rectangle_markup_paints_border(isolated_dir):
    raster = _blank()
    raster.draw_rectangle(10, 8, 40, 28, MARKUP_COLOR, stroke=2)
    assert raster.pixel(10, 8) == MARKUP_COLOR
    assert raster.pixel(40, 28) == MARKUP_COLOR
    assert raster.pixel(25, 18) == (240, 240, 240)
    path = os.path.join(isolated_dir, "rect.png")
    raster.save_png(path)
    loaded = Raster.load_png(path)
    assert loaded.pixel(10, 8) == MARKUP_COLOR


def test_freehand_markup_paints_stroke(isolated_dir):
    raster = _blank()
    raster.draw_freehand([(5, 5), (20, 5), (20, 25)], MARKUP_COLOR, stroke=3)
    assert raster.pixel(12, 5) == MARKUP_COLOR
    assert raster.pixel(20, 15) == MARKUP_COLOR
    path = os.path.join(isolated_dir, "freehand.png")
    raster.save_png(path)
    assert os.path.getsize(path) > 0


def test_highlight_blends_without_covering_fully():
    raster = _blank(color=(0, 0, 0))
    raster.draw_highlight_rect(4, 4, 20, 16, HIGHLIGHT_COLOR)
    pixel = raster.pixel(10, 10)
    assert pixel != (0, 0, 0)
    assert pixel != HIGHLIGHT_COLOR
    assert pixel[0] > pixel[2]


def test_crop_rejects_tiny_selection():
    assert crop_is_usable(0, 0, 20, 20)
    assert not crop_is_usable(0, 0, 2, 2)


def test_blit_places_monitor_tile_without_display():
    canvas = Raster(8, 4)
    canvas.fill((0, 0, 0))
    left = Raster(4, 4)
    left.fill((10, 20, 30))
    right = Raster(4, 4)
    right.fill((40, 50, 60))
    canvas.blit(left, 0, 0)
    canvas.blit(right, 4, 0)
    assert canvas.pixel(0, 0) == (10, 20, 30)
    assert canvas.pixel(3, 3) == (10, 20, 30)
    assert canvas.pixel(4, 0) == (40, 50, 60)
    assert canvas.pixel(7, 3) == (40, 50, 60)


def test_monitor_rects_clip_to_root_and_cover_dual_head():
    rects = monitor_capture_rects(
        3840, 1080,
        [(1920, 0, 1920, 1080), (0, 0, 1920, 1080)],
    )
    assert rects == [(1920, 0, 1920, 1080), (0, 0, 1920, 1080)]
    assert monitor_capture_rects(1920, 1080, []) == [(0, 0, 1920, 1080)]
    clipped = monitor_capture_rects(100, 50, [(-10, -5, 30, 20)])
    assert clipped == [(0, 0, 20, 15)]


def test_capture_tiles_keep_dual_monitor_under_request_limit():
    tiles = capture_tiles(0, 0, 3840, 1080, bytes_per_pixel=4, max_bytes=4 * 1024 * 1024)
    assert tiles
    assert tiles[0][1] == 0
    assert sum(tile[3] for tile in tiles) == 1080
    for _x, _y, width, height in tiles:
        assert width == 3840
        assert width * height * 4 <= 4 * 1024 * 1024
    rebuilt = Raster(3840, 8)
    rebuilt.fill((1, 2, 3))
    piece = rebuilt.crop(0, 0, 3840, 8)
    assert piece.pixel(100, 3) == (1, 2, 3)


def test_png_roundtrip_does_not_touch_todo_json(isolated_dir):
    before = _snapshot_real_todo()
    raster = _blank()
    path = os.path.join(isolated_dir, "roundtrip.png")
    raster.save_png(path)
    Raster.load_png(path)
    assert isolated_dir in os.path.abspath(path)
    _assert_real_todo_untouched(before)


def test_image_work_runs_off_caller_thread(isolated_dir):
    raster = _blank()
    box = {}

    def work():
        box["thread"] = threading.current_thread().name
        path = os.path.join(isolated_dir, "thread.png")
        raster.draw_rectangle(2, 2, 20, 20)
        return raster.save_png(path)

    thread = threading.Thread(target=work, name="image-worker")
    thread.start()
    thread.join(timeout=5)
    assert box["thread"] == "image-worker"
    assert os.path.isfile(os.path.join(isolated_dir, "thread.png"))


class _FakeWindow:
    def __init__(self, visible=True):
        self._visible = visible
        self.hides = 0
        self.shows = 0

    def get_visible(self):
        return self._visible

    def hide(self):
        self._visible = False
        self.hides += 1

    def show(self):
        self._visible = True
        self.shows += 1

    def show_all(self):
        self.show()


def test_hide_then_restore_widget_and_fab():
    widget = _FakeWindow(True)
    fab = _FakeWindow(False)
    state = hide_windows([widget, fab])
    assert widget.get_visible() is False
    assert fab.get_visible() is False
    restore_windows(state)
    assert widget.get_visible() is True
    assert fab.get_visible() is False
    assert windows_still_mapped(state) is True


def _gtk_available():
    if not os.environ.get("DISPLAY"):
        return False
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        Gtk.init_check()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="DISPLAY no disponible")
def test_x11_capture_matches_screen_and_runs_in_worker(isolated_dir):
    box = {}

    def worker():
        box["thread"] = threading.current_thread().name
        box["raster"] = capture_root_raster()
        box["path"] = capture_root_png(os.path.join(isolated_dir, "root.png"))

    thread = threading.Thread(target=worker, name="capture-worker")
    thread.start()
    thread.join(timeout=20)
    assert box["thread"] == "capture-worker"
    raster = box["raster"]
    assert raster.width >= 320
    assert raster.height >= 200
    assert os.path.isfile(box["path"])
    loaded = Raster.load_png(box["path"])
    assert loaded.width == raster.width
    assert loaded.height == raster.height


@pytest.mark.skipif(not _gtk_available(), reason="GTK/display no disponible")
def test_editor_is_separate_window_and_can_crop_mark_save(isolated_dir):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gtk
    from todo_widget.screenshot_editor import ScreenshotEditor

    raster = _blank(120, 80, (200, 200, 200))
    editor = ScreenshotEditor(raster, source_path="sintetica", output_dir=isolated_dir)
    try:
        assert editor.get_decorated() is True
        assert editor._keep_above is True
        assert editor.get_type_hint() == Gdk.WindowTypeHint.DIALOG
        width, height = editor.get_default_size()
        assert width >= 640
        assert height >= 420
        assert width != 300

        editor.show_all()
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)

        assert editor.apply_crop(10, 10, 90, 60)
        assert editor.raster().width == 81
        assert editor.raster().height == 51

        editor.add_rectangle(4, 4, 30, 20)
        editor.add_highlight(32, 8, 60, 28)
        editor.add_freehand([(6, 40), (20, 44), (40, 42)])
        assert editor.raster().pixel(4, 4) == MARKUP_COLOR
        highlight = editor.raster().pixel(40, 16)
        assert highlight != (200, 200, 200)

        path = os.path.join(isolated_dir, "editada.png")
        editor.save_png_sync(path)
        saved = Raster.load_png(path)
        assert saved.width == 81
        assert saved.pixel(4, 4) == MARKUP_COLOR
    finally:
        editor.destroy()
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)


def _save_system_clipboard():
    import subprocess
    try:
        result = subprocess.run(
            ["xsel", "--clipboard", "--output"],
            capture_output=True,
            timeout=2,
        )
        return result.stdout
    except Exception:
        return None


def _restore_system_clipboard(payload):
    import subprocess
    if payload is None:
        return
    try:
        subprocess.run(
            ["xsel", "--clipboard", "--input"],
            input=payload,
            timeout=2,
            check=False,
        )
    except Exception:
        pass


@pytest.mark.skipif(not _gtk_available(), reason="GTK/display no disponible")
def test_editor_copy_uses_current_raster_after_crop_and_markup(isolated_dir):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gtk
    from todo_widget.screenshot_editor import ScreenshotEditor

    before = _save_system_clipboard()
    editor = ScreenshotEditor(_blank(120, 80, (200, 200, 200)), output_dir=isolated_dir)
    try:
        editor.show_all()
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        assert editor.apply_crop(10, 10, 90, 60)
        editor.add_rectangle(4, 4, 30, 20)
        editor.copy_current_image()
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        image = clipboard.wait_for_image()
        assert image is not None
        assert image.get_width() == 81
        assert image.get_height() == 51
        assert image.get_width() == editor.raster().width
        labels = []

        def walk(widget):
            if isinstance(widget, Gtk.Button):
                labels.append(widget.get_label())
            if isinstance(widget, Gtk.Container):
                for child in widget.get_children():
                    walk(child)

        walk(editor)
        assert "Copiar" in labels
    finally:
        editor.destroy()
        _restore_system_clipboard(before)
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)


@pytest.mark.skipif(not _gtk_available(), reason="GTK/display no disponible")
def test_save_png_async_uses_idle_callback(isolated_dir):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk, GLib
    from todo_widget.screenshot_editor import ScreenshotEditor

    editor = ScreenshotEditor(_blank(), output_dir=isolated_dir)
    path = os.path.join(isolated_dir, "async.png")
    box = {}

    def on_saved(result, error):
        box["result"] = result
        box["error"] = error

    try:
        editor.save_png(path, on_saved=on_saved)
        deadline = time.time() + 4
        ctx = GLib.MainContext.default()
        while time.time() < deadline and "result" not in box and "error" not in box:
            while ctx.pending():
                ctx.iteration(False)
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)
            time.sleep(0.02)
        assert box.get("error") is None
        assert box.get("result") == path
        assert os.path.isfile(path)
    finally:
        editor.destroy()


@pytest.mark.skipif(not _gtk_available(), reason="GTK/display no disponible")
def test_controller_hides_windows_captures_and_opens_editor(isolated_dir):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk, GLib
    from todo_widget.screenshot_editor import ScreenshotController

    widget = Gtk.Window()
    widget.set_title("todo-widget-test")
    widget.set_default_size(220, 160)
    widget.show_all()
    fab = Gtk.Window()
    fab.set_title("todo-fab-test")
    fab.set_default_size(48, 48)
    fab.show_all()
    while Gtk.events_pending():
        Gtk.main_iteration_do(False)

    controller = ScreenshotController(lambda: [widget, fab], output_dir=isolated_dir)
    try:
        controller.start()
        assert widget.get_visible() is False
        assert fab.get_visible() is False
        deadline = time.time() + 20
        ctx = GLib.MainContext.default()
        while time.time() < deadline and controller.editor() is None and not controller.last_error:
            while ctx.pending():
                ctx.iteration(False)
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)
            time.sleep(0.03)
        assert controller.last_error is None, controller.last_error
        editor = controller.editor()
        assert editor is not None
        assert editor.get_visible() is True
        assert widget.get_visible() is True
        assert fab.get_visible() is True
        assert controller.capture_thread_name == "todo-screenshot"
        assert controller.last_capture_path
        assert os.path.isfile(controller.last_capture_path)
        assert isolated_dir in os.path.abspath(controller.last_capture_path)
        assert widget.get_mapped() is True
        assert editor._keep_above is True
        first_editor = editor
        controller.start()
        assert first_editor.get_visible() is False
        deadline = time.time() + 20
        while time.time() < deadline and (
            controller.editor() is first_editor or controller.editor() is None
        ) and not controller.last_error:
            while ctx.pending():
                ctx.iteration(False)
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)
            time.sleep(0.03)
        assert controller.last_error is None, controller.last_error
        assert controller.editor() is not None
        assert controller.editor() is not first_editor
        assert controller.editor().get_visible() is True
    finally:
        controller.shutdown()
        widget.destroy()
        fab.destroy()
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)


@pytest.mark.skipif(not _gtk_available(), reason="GTK/display no disponible")
def test_capture_omits_hidden_magenta_window(isolated_dir):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk, Gdk, GLib
    from todo_widget.screenshot import Raster
    from todo_widget.screenshot_editor import ScreenshotController

    magenta = Gtk.Window()
    magenta.set_decorated(False)
    magenta.set_keep_above(True)
    magenta.set_default_size(180, 140)
    magenta.move(30, 30)
    area = Gtk.DrawingArea()

    def paint(_w, cr):
        cr.set_source_rgb(1, 0, 1)
        cr.paint()
        return False

    area.connect("draw", paint)
    magenta.add(area)
    magenta.show_all()
    deadline = time.time() + 1.5
    while time.time() < deadline:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(0.02)

    before = capture_root_raster()
    assert before.pixel(80, 80)[0] > 200 and before.pixel(80, 80)[2] > 200

    controller = ScreenshotController(lambda: [magenta], output_dir=isolated_dir)
    try:
        controller.start()
        deadline = time.time() + 20
        ctx = GLib.MainContext.default()
        while time.time() < deadline and controller.editor() is None and not controller.last_error:
            while ctx.pending():
                ctx.iteration(False)
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)
            time.sleep(0.03)
        assert controller.last_error is None, controller.last_error
        shot = Raster.load_png(controller.last_capture_path)
        pixel = shot.pixel(80, 80)
        assert not (pixel[0] > 200 and pixel[1] < 40 and pixel[2] > 200), pixel
        assert magenta.get_visible() is True
    finally:
        controller.shutdown()
        magenta.destroy()
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)


def test_run_off_gtk_delivers_error():
    import gi
    from gi.repository import GLib

    box = {}

    def work():
        raise ScreenshotError("fallo de prueba")

    def done(result, error):
        box["result"] = result
        box["error"] = error

    run_off_gtk(work, done)
    deadline = time.time() + 3
    ctx = GLib.MainContext.default()
    while time.time() < deadline and "error" not in box:
        while ctx.pending():
            ctx.iteration(False)
        time.sleep(0.02)
    assert box["result"] is None
    assert isinstance(box["error"], ScreenshotError)


def test_wayland_session_detects_xdg_and_wayland_display(monkeypatch):
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    assert session_is_wayland() is True
    monkeypatch.setenv("XDG_SESSION_TYPE", "x11")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    assert session_is_wayland() is True
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.setenv("XDG_SESSION_TYPE", "x11")
    assert session_is_wayland() is False


def test_wayland_notice_asks_to_authorize_portal():
    text = wayland_permission_notice().lower()
    assert "portal" in text
    assert "autorices" in text


def test_x11_capture_screen_keeps_root_path(monkeypatch):
    sentinel = _blank(12, 8, (1, 2, 3))
    monkeypatch.setattr(screenshot_mod, "session_is_wayland", lambda: False)
    monkeypatch.setattr(screenshot_mod, "capture_root_raster", lambda: sentinel)

    def boom():
        raise AssertionError("Wayland capture should not run on X11 success")

    monkeypatch.setattr(screenshot_mod, "capture_wayland_raster", boom)
    raster = capture_screen_raster()
    assert raster.width == 12
    assert raster.pixel(0, 0) == (1, 2, 3)


def test_wayland_capture_screen_skips_xgetimage(monkeypatch):
    sentinel = _blank(9, 7, (9, 8, 7))
    monkeypatch.setattr(screenshot_mod, "session_is_wayland", lambda: True)

    def boom():
        raise AssertionError("XGetImage should not run on Wayland")

    monkeypatch.setattr(screenshot_mod, "capture_root_raster", boom)
    monkeypatch.setattr(screenshot_mod, "capture_wayland_raster", lambda: sentinel)
    raster = capture_screen_raster()
    assert raster.width == 9
    assert raster.height == 7


def test_xgetimage_badmatch_falls_back_to_desktop_capture(monkeypatch):
    sentinel = _blank(6, 4, (4, 5, 6))
    monkeypatch.setattr(screenshot_mod, "session_is_wayland", lambda: False)

    def bad_match():
        raise ScreenshotError("XGetImage falló con BadMatch en la raíz X11 (1920×1080+0+0).")

    monkeypatch.setattr(screenshot_mod, "capture_root_raster", bad_match)
    monkeypatch.setattr(screenshot_mod, "capture_wayland_raster", lambda: sentinel)
    raster = capture_screen_raster()
    assert raster.pixel(1, 1) == (4, 5, 6)


def test_badmatch_error_is_not_only_x11_when_fallback_fails(monkeypatch):
    monkeypatch.setattr(screenshot_mod, "session_is_wayland", lambda: False)

    def bad_match():
        raise ScreenshotError("XGetImage falló con BadMatch en la raíz X11.")

    def portal_fail():
        raise ScreenshotError("El portal de captura no respondió. " + wayland_permission_notice())

    monkeypatch.setattr(screenshot_mod, "capture_root_raster", bad_match)
    monkeypatch.setattr(screenshot_mod, "capture_wayland_raster", portal_fail)
    try:
        capture_screen_raster()
        assert False, "expected ScreenshotError"
    except ScreenshotError as exc:
        text = str(exc)
        assert "BadMatch" in text
        assert "portal" in text.lower()
        assert "autorices" in text.lower()


def test_wayland_grabbers_try_portal_after_denied_shell(monkeypatch):
    sentinel = _blank(5, 5, (10, 20, 30))
    monkeypatch.setattr(screenshot_mod, "_capture_with_gnome_screenshot", lambda: None)

    def denied():
        raise ScreenshotError("org.gnome.Shell.Screenshot no está permitido: AccessDenied")

    monkeypatch.setattr(screenshot_mod, "_capture_with_gnome_shell", denied)
    monkeypatch.setattr(screenshot_mod, "_capture_with_portal", lambda: sentinel)
    raster = capture_wayland_raster()
    assert raster.width == 5
    assert raster.pixel(0, 0) == (10, 20, 30)
