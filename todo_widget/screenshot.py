"""Screen capture and raster edits for the screenshot tool.

X11 reads the root window. Wayland/GNOME uses the desktop portal (and
allowlisted helpers when present). PNG encode/decode run off the GTK thread.
Callers deliver results with GLib.idle_add.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import threading
import time
from datetime import datetime
from typing import Callable, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import unquote, urlparse

import gi

gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gio", "2.0")
from gi.repository import GdkPixbuf, Gio, GLib

RGB = Tuple[int, int, int]
Point = Tuple[int, int]

HIGHLIGHT_COLOR: RGB = (255, 214, 0)
MARKUP_COLOR: RGB = (220, 40, 40)
HIGHLIGHT_ALPHA = 0.38
DEFAULT_STROKE = 3
HIGHLIGHT_STROKE = 18
MIN_CROP = 8

ZPixmap = 2
AllPlanes = ctypes.c_ulong(-1).value
# Stay well below the X11 maximum request/reply size. A 3840×1080 ZPixmap
# is ~16.5 MiB; this session's extended limit is ~16.7 MiB.
MAX_CAPTURE_TILE_BYTES = 4 * 1024 * 1024
CAPTURE_RETRIES = 3
CaptureRect = Tuple[int, int, int, int]

X11_BAD_MATCH = 8
X11_GET_IMAGE = 73
PORTAL_CAPTURE_TIMEOUT_S = 90
HELPER_CAPTURE_TIMEOUT_S = 20
WAYLAND_PERMISSION_NOTICE = (
    "En Wayland, GNOME puede pedir que autorices la captura de pantalla. "
    "Si aparece el diálogo del portal, acéptalo."
)

_PORTAL_PARENT = ""
_PORTAL_TIMEOUT_S = PORTAL_CAPTURE_TIMEOUT_S
_X_ERROR_HANDLER = None
_X_ERROR_PREV = None
_X_ERROR_DISPLAY = None
_X_ERROR_CODE = 0
_X_ERROR_REQUEST = 0
_X_ERROR_LOCK = threading.Lock()


class ScreenshotError(Exception):
    """Capture or image error with a user-facing message."""


def default_screenshot_dir() -> str:
    override = os.environ.get("TODO_WIDGET_SCREENSHOT_DIR")
    if override:
        return os.path.abspath(override)
    from .constants import SCREENSHOT_DIR
    return SCREENSHOT_DIR


def default_capture_path(directory: Optional[str] = None) -> str:
    folder = directory or default_screenshot_dir()
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return os.path.join(folder, f"captura-{stamp}.png")


def run_off_gtk(work: Callable, on_done: Callable) -> threading.Thread:
    """Run work() on a daemon thread and deliver (result, error) via idle_add."""

    def worker():
        result = None
        error = None
        try:
            result = work()
        except Exception as exc:  # noqa: BLE001 — surface any capture/image failure
            error = exc
        GLib.idle_add(_deliver, on_done, result, error)

    thread = threading.Thread(target=worker, name="todo-screenshot", daemon=True)
    thread.start()
    return thread


def _deliver(on_done, result, error):
    on_done(result, error)
    return False


class Raster:
    """RGB image buffer. Pixel (0, 0) is the top-left corner."""

    def __init__(self, width: int, height: int, pixels: Optional[bytearray] = None):
        if width < 1 or height < 1:
            raise ScreenshotError("La imagen no tiene tamaño válido.")
        self.width = int(width)
        self.height = int(height)
        expected = self.width * self.height * 3
        if pixels is None:
            self.pixels = bytearray(expected)
        else:
            if len(pixels) != expected:
                raise ScreenshotError("El búfer de píxeles no coincide con el tamaño.")
            self.pixels = pixels if isinstance(pixels, bytearray) else bytearray(pixels)

    def copy(self) -> "Raster":
        return Raster(self.width, self.height, bytearray(self.pixels))

    def pixel(self, x: int, y: int) -> RGB:
        self._check_xy(x, y)
        i = (y * self.width + x) * 3
        return self.pixels[i], self.pixels[i + 1], self.pixels[i + 2]

    def set_pixel(self, x: int, y: int, color: RGB) -> None:
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return
        i = (y * self.width + x) * 3
        self.pixels[i] = color[0]
        self.pixels[i + 1] = color[1]
        self.pixels[i + 2] = color[2]

    def blend_pixel(self, x: int, y: int, color: RGB, alpha: float) -> None:
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return
        alpha = 0.0 if alpha < 0 else 1.0 if alpha > 1 else alpha
        i = (y * self.width + x) * 3
        inv = 1.0 - alpha
        self.pixels[i] = int(self.pixels[i] * inv + color[0] * alpha)
        self.pixels[i + 1] = int(self.pixels[i + 1] * inv + color[1] * alpha)
        self.pixels[i + 2] = int(self.pixels[i + 2] * inv + color[2] * alpha)

    def fill(self, color: RGB) -> None:
        r, g, b = color
        row = bytes((r, g, b)) * self.width
        for y in range(self.height):
            start = y * self.width * 3
            self.pixels[start:start + self.width * 3] = row

    def crop(self, x: int, y: int, width: int, height: int) -> "Raster":
        x = int(x)
        y = int(y)
        width = int(width)
        height = int(height)
        x = max(0, min(x, self.width - 1))
        y = max(0, min(y, self.height - 1))
        width = max(1, min(width, self.width - x))
        height = max(1, min(height, self.height - y))
        out = Raster(width, height)
        src_stride = self.width * 3
        dst_stride = width * 3
        for row in range(height):
            src = ((y + row) * src_stride) + (x * 3)
            dst = row * dst_stride
            out.pixels[dst:dst + dst_stride] = self.pixels[src:src + dst_stride]
        return out

    def blit(self, src: "Raster", dx: int, dy: int) -> None:
        """Copy src into this raster with top-left at (dx, dy). Clips to bounds."""
        dx = int(dx)
        dy = int(dy)
        src_x = 0
        src_y = 0
        if dx < 0:
            src_x = -dx
            dx = 0
        if dy < 0:
            src_y = -dy
            dy = 0
        width = min(src.width - src_x, self.width - dx)
        height = min(src.height - src_y, self.height - dy)
        if width < 1 or height < 1:
            return
        src_stride = src.width * 3
        dst_stride = self.width * 3
        row_bytes = width * 3
        for row in range(height):
            src_i = ((src_y + row) * src_stride) + (src_x * 3)
            dst_i = ((dy + row) * dst_stride) + (dx * 3)
            self.pixels[dst_i:dst_i + row_bytes] = src.pixels[src_i:src_i + row_bytes]

    def draw_rectangle(
        self,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        color: RGB = MARKUP_COLOR,
        stroke: int = DEFAULT_STROKE,
    ) -> None:
        left, top, width, height = normalize_rect(x0, y0, x1, y1)
        right = left + width - 1
        bottom = top + height - 1
        stroke = max(1, int(stroke))
        for t in range(stroke):
            self._hline(left, right, top + t, color)
            self._hline(left, right, bottom - t, color)
            self._vline(top, bottom, left + t, color)
            self._vline(top, bottom, right - t, color)

    def draw_freehand(
        self,
        points: Sequence[Point],
        color: RGB = MARKUP_COLOR,
        stroke: int = DEFAULT_STROKE,
        highlight: bool = False,
    ) -> None:
        if not points:
            return
        stroke = max(1, int(stroke if not highlight else max(stroke, HIGHLIGHT_STROKE)))
        prev = points[0]
        self._stamp(prev[0], prev[1], color, stroke, highlight)
        for point in points[1:]:
            for x, y in _line_points(prev[0], prev[1], point[0], point[1]):
                self._stamp(x, y, color, stroke, highlight)
            prev = point

    def draw_highlight_rect(
        self,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        color: RGB = HIGHLIGHT_COLOR,
        alpha: float = HIGHLIGHT_ALPHA,
    ) -> None:
        left, top, width, height = normalize_rect(x0, y0, x1, y1)
        right = min(self.width, left + width)
        bottom = min(self.height, top + height)
        left = max(0, left)
        top = max(0, top)
        for y in range(top, bottom):
            for x in range(left, right):
                self.blend_pixel(x, y, color, alpha)

    def _stamp(self, x: int, y: int, color: RGB, stroke: int, highlight: bool) -> None:
        radius = max(0, stroke // 2)
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                if dx * dx + dy * dy > radius * radius + radius:
                    continue
                if highlight:
                    self.blend_pixel(x + dx, y + dy, color, HIGHLIGHT_ALPHA)
                else:
                    self.set_pixel(x + dx, y + dy, color)

    def _hline(self, x0: int, x1: int, y: int, color: RGB) -> None:
        if y < 0 or y >= self.height:
            return
        if x0 > x1:
            x0, x1 = x1, x0
        x0 = max(0, x0)
        x1 = min(self.width - 1, x1)
        for x in range(x0, x1 + 1):
            self.set_pixel(x, y, color)

    def _vline(self, y0: int, y1: int, x: int, color: RGB) -> None:
        if x < 0 or x >= self.width:
            return
        if y0 > y1:
            y0, y1 = y1, y0
        y0 = max(0, y0)
        y1 = min(self.height - 1, y1)
        for y in range(y0, y1 + 1):
            self.set_pixel(x, y, color)

    def _check_xy(self, x: int, y: int) -> None:
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            raise ScreenshotError("Coordenada fuera de la imagen.")

    def to_pixbuf(self):
        data = GLib.Bytes.new(bytes(self.pixels))
        pixbuf = GdkPixbuf.Pixbuf.new_from_bytes(
            data,
            GdkPixbuf.Colorspace.RGB,
            False,
            8,
            self.width,
            self.height,
            self.width * 3,
        )
        pixbuf._todo_pixel_bytes = data  # keep the buffer alive
        return pixbuf

    def save_png(self, path: str) -> str:
        directory = os.path.dirname(os.path.abspath(path))
        if directory:
            os.makedirs(directory, exist_ok=True)
        pixbuf = self.to_pixbuf()
        pixbuf.savev(path, "png", [], [])
        return path

    @classmethod
    def load_png(cls, path: str) -> "Raster":
        if not os.path.isfile(path):
            raise ScreenshotError("No se encontró la captura.")
        pixbuf = GdkPixbuf.Pixbuf.new_from_file(path)
        return cls.from_pixbuf(pixbuf)

    @classmethod
    def from_pixbuf(cls, pixbuf) -> "Raster":
        width = pixbuf.get_width()
        height = pixbuf.get_height()
        channels = pixbuf.get_n_channels()
        rowstride = pixbuf.get_rowstride()
        raw = pixbuf.get_pixels()
        pixels = bytearray(width * height * 3)
        has_alpha = pixbuf.get_has_alpha()
        for y in range(height):
            row = y * rowstride
            dest = y * width * 3
            for x in range(width):
                i = row + x * channels
                r, g, b = raw[i], raw[i + 1], raw[i + 2]
                if has_alpha:
                    a = raw[i + 3] / 255.0
                    r = int(r * a + 255 * (1 - a))
                    g = int(g * a + 255 * (1 - a))
                    b = int(b * a + 255 * (1 - a))
                j = dest + x * 3
                pixels[j] = r
                pixels[j + 1] = g
                pixels[j + 2] = b
        return cls(width, height, pixels)


def normalize_rect(x0: int, y0: int, x1: int, y1: int) -> Tuple[int, int, int, int]:
    left = int(min(x0, x1))
    top = int(min(y0, y1))
    width = int(abs(x1 - x0)) + 1
    height = int(abs(y1 - y0)) + 1
    return left, top, width, height


def crop_is_usable(x0: int, y0: int, x1: int, y1: int) -> bool:
    _left, _top, width, height = normalize_rect(x0, y0, x1, y1)
    return width >= MIN_CROP and height >= MIN_CROP


def _line_points(x0: int, y0: int, x1: int, y1: int) -> Iterable[Point]:
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    x, y = x0, y0
    while True:
        yield x, y
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x += sx
        if e2 <= dx:
            err += dx
            y += sy


class _XErrorEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("resourceid", ctypes.c_ulong),
        ("serial", ctypes.c_ulong),
        ("error_code", ctypes.c_ubyte),
        ("request_code", ctypes.c_ubyte),
        ("minor_code", ctypes.c_ubyte),
    ]


_XErrorHandler = ctypes.CFUNCTYPE(
    ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(_XErrorEvent),
)


class _XImage(ctypes.Structure):
    _fields_ = [
        ("width", ctypes.c_int),
        ("height", ctypes.c_int),
        ("xoffset", ctypes.c_int),
        ("format", ctypes.c_int),
        ("data", ctypes.c_void_p),
        ("byte_order", ctypes.c_int),
        ("bitmap_unit", ctypes.c_int),
        ("bitmap_bit_order", ctypes.c_int),
        ("bitmap_pad", ctypes.c_int),
        ("depth", ctypes.c_int),
        ("bytes_per_line", ctypes.c_int),
        ("bits_per_pixel", ctypes.c_int),
        ("red_mask", ctypes.c_ulong),
        ("green_mask", ctypes.c_ulong),
        ("blue_mask", ctypes.c_ulong),
    ]


def _mask_shift(mask: int) -> int:
    if not mask:
        return 0
    shift = 0
    while mask & 1 == 0:
        mask >>= 1
        shift += 1
    return shift


def _mask_bits(mask: int) -> int:
    bits = 0
    while mask:
        bits += mask & 1
        mask >>= 1
    return bits


def _scale_channel(value: int, bits: int) -> int:
    if bits <= 0:
        return 0
    if bits >= 8:
        return (value >> (bits - 8)) & 0xFF
    max_in = (1 << bits) - 1
    return int(round(value * 255 / max_in)) if max_in else 0


def monitor_capture_rects(
    root_w: int, root_h: int, monitors: Sequence[CaptureRect],
) -> List[CaptureRect]:
    """Clip monitor rectangles to the root. Fall back to the whole root."""
    clipped: List[CaptureRect] = []
    for x, y, width, height in monitors:
        left = max(0, int(x))
        top = max(0, int(y))
        right = min(int(root_w), int(x) + int(width))
        bottom = min(int(root_h), int(y) + int(height))
        if right - left >= 1 and bottom - top >= 1:
            clipped.append((left, top, right - left, bottom - top))
    if clipped:
        return clipped
    if root_w >= 1 and root_h >= 1:
        return [(0, 0, int(root_w), int(root_h))]
    return []


def capture_tiles(
    x: int, y: int, width: int, height: int,
    bytes_per_pixel: int = 4,
    max_bytes: int = MAX_CAPTURE_TILE_BYTES,
) -> List[CaptureRect]:
    """Split a rectangle into horizontal strips under max_bytes."""
    width = int(width)
    height = int(height)
    if width < 1 or height < 1:
        return []
    row_bytes = max(1, width * max(1, int(bytes_per_pixel)))
    tile_h = max(1, min(height, int(max_bytes) // row_bytes))
    tiles: List[CaptureRect] = []
    offset = 0
    while offset < height:
        strip_h = min(tile_h, height - offset)
        tiles.append((int(x), int(y) + offset, width, strip_h))
        offset += strip_h
    return tiles


def session_is_wayland() -> bool:
    """True when the compositor is Wayland, even if DISPLAY points at Xwayland."""
    session = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
    if session == "wayland":
        return True
    if os.environ.get("WAYLAND_DISPLAY"):
        return True
    return False


def wayland_permission_notice() -> str:
    return WAYLAND_PERMISSION_NOTICE


def capture_needs_permission_notice() -> bool:
    return session_is_wayland()


def set_portal_parent_window(parent_window: str) -> None:
    global _PORTAL_PARENT
    _PORTAL_PARENT = parent_window or ""


def set_portal_timeout(seconds: int) -> None:
    global _PORTAL_TIMEOUT_S
    _PORTAL_TIMEOUT_S = max(5, int(seconds))


def capture_screen_raster() -> Raster:
    """Capture the desktop. X11 keeps the root-window path; Wayland uses GNOME."""
    if session_is_wayland():
        return capture_wayland_raster()
    try:
        return capture_root_raster()
    except ScreenshotError as x11_error:
        try:
            return capture_wayland_raster()
        except ScreenshotError as desktop_error:
            raise ScreenshotError(
                f"{x11_error} Se intentó la captura de escritorio y también falló: "
                f"{desktop_error}"
            ) from desktop_error


def capture_wayland_raster() -> Raster:
    """Capture on GNOME/Wayland without wlr-screencopy or XGetImage."""
    errors: List[str] = []
    grabbers = (
        _capture_with_gnome_screenshot,
        _capture_with_gnome_shell,
        _capture_with_portal,
    )
    for grabber in grabbers:
        try:
            raster = grabber()
        except ScreenshotError as exc:
            errors.append(str(exc))
            continue
        if raster is not None:
            return raster
    detail = " ".join(errors) if errors else "No hubo método de captura disponible."
    raise ScreenshotError(
        "No se pudo capturar en Wayland. "
        + WAYLAND_PERMISSION_NOTICE
        + " "
        + detail
    )


def capture_root_raster() -> Raster:
    """Read the X11 root window. Safe to call from a worker thread."""
    display_name = os.environ.get("DISPLAY")
    if not display_name:
        raise ScreenshotError("No hay DISPLAY X11 para capturar la pantalla.")

    x11 = ctypes.cdll.LoadLibrary("libX11.so.6")
    _bind_x11_capture(x11)
    display = x11.XOpenDisplay(display_name.encode())
    if not display:
        raise ScreenshotError("No se pudo abrir la pantalla X11.")

    _install_x_error_handler(x11, display)
    try:
        last_error = "XGetImage no devolvió la captura."
        for attempt in range(CAPTURE_RETRIES):
            try:
                return _capture_root_once(x11, display)
            except ScreenshotError as exc:
                last_error = str(exc)
                if "BadMatch" in last_error or attempt + 1 >= CAPTURE_RETRIES:
                    break
                time.sleep(0.08)
                x11.XSync(display, 0)
        raise ScreenshotError(last_error)
    finally:
        _restore_x_error_handler(x11)
        x11.XCloseDisplay(display)


def _capture_root_once(x11, display) -> Raster:
    root = x11.XDefaultRootWindow(display)
    width, height = _root_geometry(x11, display, root)
    if width < 1 or height < 1:
        raise ScreenshotError("La pantalla X11 no tiene tamaño.")
    monitors = _xinerama_rects(x11, display)
    rects = monitor_capture_rects(width, height, monitors)
    raster = Raster(width, height)
    covered = 0
    for rect in rects:
        tile = _capture_rect_raster(x11, display, root, rect)
        raster.blit(tile, rect[0], rect[1])
        covered += rect[2] * rect[3]
    if covered < 1:
        raise ScreenshotError("XGetImage no devolvió la captura.")
    return raster


def _root_geometry(x11, display, root) -> Tuple[int, int]:
    root_return = ctypes.c_ulong()
    x = ctypes.c_int()
    y = ctypes.c_int()
    width = ctypes.c_uint()
    height = ctypes.c_uint()
    border = ctypes.c_uint()
    depth = ctypes.c_uint()
    ok = x11.XGetGeometry(
        display, root,
        ctypes.byref(root_return),
        ctypes.byref(x), ctypes.byref(y),
        ctypes.byref(width), ctypes.byref(height),
        ctypes.byref(border), ctypes.byref(depth),
    )
    if ok and int(width.value) >= 1 and int(height.value) >= 1:
        return int(width.value), int(height.value)
    screen = x11.XDefaultScreen(display)
    return int(x11.XDisplayWidth(display, screen)), int(x11.XDisplayHeight(display, screen))


class _XineramaScreenInfo(ctypes.Structure):
    _fields_ = [
        ("screen_number", ctypes.c_int),
        ("x_org", ctypes.c_short),
        ("y_org", ctypes.c_short),
        ("width", ctypes.c_short),
        ("height", ctypes.c_short),
    ]


def _xinerama_rects(x11, display) -> List[CaptureRect]:
    try:
        xinerama = ctypes.cdll.LoadLibrary("libXinerama.so.1")
    except OSError:
        return []
    xinerama.XineramaIsActive.restype = ctypes.c_int
    xinerama.XineramaIsActive.argtypes = [ctypes.c_void_p]
    xinerama.XineramaQueryScreens.restype = ctypes.POINTER(_XineramaScreenInfo)
    xinerama.XineramaQueryScreens.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
    if not xinerama.XineramaIsActive(display):
        return []
    count = ctypes.c_int()
    screens = xinerama.XineramaQueryScreens(display, ctypes.byref(count))
    rects: List[CaptureRect] = []
    try:
        for index in range(max(0, int(count.value))):
            info = screens[index]
            rects.append((int(info.x_org), int(info.y_org), int(info.width), int(info.height)))
    finally:
        if screens:
            x11.XFree(screens)
    return rects


def _capture_rect_raster(x11, display, root, rect: CaptureRect) -> Raster:
    x, y, width, height = rect
    image_ptr = x11.XGetImage(display, root, x, y, width, height, AllPlanes, ZPixmap)
    if image_ptr:
        try:
            image = ctypes.cast(image_ptr, ctypes.POINTER(_XImage)).contents
            return _ximage_to_raster(image)
        finally:
            _free_ximage(x11, image_ptr)
    _raise_if_xgetimage_bad_match(x11, display, width, height, x, y)
    tiles = capture_tiles(x, y, width, height)
    if len(tiles) == 1 and tiles[0] == (x, y, width, height):
        raise ScreenshotError(
            f"XGetImage no devolvió la captura ({width}×{height}+{x}+{y})."
        )
    raster = Raster(width, height)
    for tile_x, tile_y, tile_w, tile_h in tiles:
        image_ptr = x11.XGetImage(
            display, root, tile_x, tile_y, tile_w, tile_h, AllPlanes, ZPixmap,
        )
        if not image_ptr:
            _raise_if_xgetimage_bad_match(x11, display, tile_w, tile_h, tile_x, tile_y)
            raise ScreenshotError(
                f"XGetImage no devolvió la captura ({tile_w}×{tile_h}+{tile_x}+{tile_y})."
            )
        try:
            image = ctypes.cast(image_ptr, ctypes.POINTER(_XImage)).contents
            raster.blit(_ximage_to_raster(image), tile_x - x, tile_y - y)
        finally:
            _free_ximage(x11, image_ptr)
    return raster


def _raise_if_xgetimage_bad_match(x11, display, width, height, x, y) -> None:
    x11.XSync(display, 0)
    code, request = _last_x_error()
    if code == X11_BAD_MATCH or (code and request == X11_GET_IMAGE):
        raise ScreenshotError(
            f"XGetImage falló con BadMatch en la raíz X11 ({width}×{height}+{x}+{y})."
        )


def _free_ximage(x11, image_ptr) -> None:
    image = ctypes.cast(image_ptr, ctypes.POINTER(_XImage)).contents
    if image.data:
        x11.XFree(image.data)
    x11.XFree(image_ptr)


def _ximage_to_raster(image: _XImage) -> Raster:
    width = int(image.width)
    height = int(image.height)
    bpp = int(image.bits_per_pixel)
    stride = int(image.bytes_per_line)
    if not image.data or width < 1 or height < 1:
        raise ScreenshotError("La captura X11 llegó vacía.")
    if bpp not in (16, 24, 32):
        raise ScreenshotError(f"Formato de píxel X11 no soportado ({bpp} bpp).")

    nbytes = stride * height
    raw = (ctypes.c_char * nbytes).from_address(image.data)
    buf = memoryview(raw).cast("B")
    lsb = int(image.byte_order) == 0  # LSBFirst
    red_mask = int(image.red_mask)
    green_mask = int(image.green_mask)
    blue_mask = int(image.blue_mask)
    bytes_per_pixel = max(1, (bpp + 7) // 8)
    pixels = bytearray(width * height * 3)

    if (
        bpp == 32
        and lsb
        and red_mask == 0xFF0000
        and green_mask == 0x00FF00
        and blue_mask == 0x0000FF
    ):
        for y in range(height):
            row = y * stride
            dest = y * width * 3
            for x in range(width):
                offset = row + x * 4
                i = dest + x * 3
                pixels[i] = buf[offset + 2]
                pixels[i + 1] = buf[offset + 1]
                pixels[i + 2] = buf[offset]
        return Raster(width, height, pixels)

    r_shift, g_shift, b_shift = _mask_shift(red_mask), _mask_shift(green_mask), _mask_shift(blue_mask)
    r_bits, g_bits, b_bits = _mask_bits(red_mask), _mask_bits(green_mask), _mask_bits(blue_mask)
    for y in range(height):
        row = y * stride
        dest = y * width * 3
        for x in range(width):
            offset = row + x * bytes_per_pixel
            chunk = bytes(buf[offset:offset + bytes_per_pixel])
            if lsb:
                value = int.from_bytes(chunk, "little")
            else:
                value = int.from_bytes(chunk, "big")
            i = dest + x * 3
            pixels[i] = _scale_channel((value & red_mask) >> r_shift, r_bits)
            pixels[i + 1] = _scale_channel((value & green_mask) >> g_shift, g_bits)
            pixels[i + 2] = _scale_channel((value & blue_mask) >> b_shift, b_bits)
    return Raster(width, height, pixels)


def _bind_x11_capture(x11) -> None:
    Display = ctypes.c_void_p
    Window = ctypes.c_ulong
    Drawable = ctypes.c_ulong
    x11.XOpenDisplay.restype = Display
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x11.XCloseDisplay.argtypes = [Display]
    x11.XSync.argtypes = [Display, ctypes.c_int]
    x11.XDefaultRootWindow.restype = Window
    x11.XDefaultRootWindow.argtypes = [Display]
    x11.XDefaultScreen.restype = ctypes.c_int
    x11.XDefaultScreen.argtypes = [Display]
    x11.XDisplayWidth.restype = ctypes.c_int
    x11.XDisplayWidth.argtypes = [Display, ctypes.c_int]
    x11.XDisplayHeight.restype = ctypes.c_int
    x11.XDisplayHeight.argtypes = [Display, ctypes.c_int]
    x11.XGetGeometry.restype = ctypes.c_int
    x11.XGetGeometry.argtypes = [
        Display, Drawable,
        ctypes.POINTER(ctypes.c_ulong),
        ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
        ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint),
        ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint),
    ]
    x11.XGetImage.restype = ctypes.c_void_p
    x11.XGetImage.argtypes = [
        Display, Window, ctypes.c_int, ctypes.c_int,
        ctypes.c_uint, ctypes.c_uint, ctypes.c_ulong, ctypes.c_int,
    ]
    x11.XFree.restype = ctypes.c_int
    x11.XFree.argtypes = [ctypes.c_void_p]
    x11.XSetErrorHandler.restype = ctypes.c_void_p
    x11.XSetErrorHandler.argtypes = [_XErrorHandler]


def capture_root_png(path: Optional[str] = None) -> str:
    raster = capture_screen_raster()
    dest = path or default_capture_path()
    return raster.save_png(dest)


def _x_error_callback(display, event_ptr):
    global _X_ERROR_CODE, _X_ERROR_REQUEST
    try:
        event = event_ptr.contents
        ours = _X_ERROR_DISPLAY
        if ours and display and int(display) == int(ours):
            with _X_ERROR_LOCK:
                _X_ERROR_CODE = int(event.error_code)
                _X_ERROR_REQUEST = int(event.request_code)
            return 0
    except Exception:
        return 0
    prev = _X_ERROR_PREV
    if prev:
        try:
            prev_handler = _XErrorHandler(prev)
            return int(prev_handler(display, event_ptr) or 0)
        except Exception:
            return 0
    return 0


def _install_x_error_handler(x11, display) -> None:
    global _X_ERROR_HANDLER, _X_ERROR_PREV, _X_ERROR_DISPLAY
    global _X_ERROR_CODE, _X_ERROR_REQUEST
    with _X_ERROR_LOCK:
        _X_ERROR_CODE = 0
        _X_ERROR_REQUEST = 0
        _X_ERROR_DISPLAY = display
        if _X_ERROR_HANDLER is None:
            _X_ERROR_HANDLER = _XErrorHandler(_x_error_callback)
        _X_ERROR_PREV = x11.XSetErrorHandler(_X_ERROR_HANDLER)


def _restore_x_error_handler(x11) -> None:
    global _X_ERROR_PREV, _X_ERROR_DISPLAY
    prev = _X_ERROR_PREV
    _X_ERROR_DISPLAY = None
    _X_ERROR_PREV = None
    if prev:
        try:
            x11.XSetErrorHandler(_XErrorHandler(prev))
        except Exception:
            x11.XSetErrorHandler(None)
    else:
        x11.XSetErrorHandler(None)


def _last_x_error() -> Tuple[int, int]:
    with _X_ERROR_LOCK:
        return int(_X_ERROR_CODE), int(_X_ERROR_REQUEST)


def _capture_with_gnome_screenshot() -> Optional[Raster]:
    binary = shutil.which("gnome-screenshot")
    if not binary:
        return None
    dest = _temp_capture_path("gnome-screenshot")
    try:
        completed = subprocess.run(
            [binary, "-f", dest],
            capture_output=True,
            timeout=HELPER_CAPTURE_TIMEOUT_S,
            check=False,
        )
        if completed.returncode != 0 or not os.path.isfile(dest):
            detail = (completed.stderr or completed.stdout or b"").decode("utf-8", "replace").strip()
            raise ScreenshotError(
                "gnome-screenshot no capturó la pantalla"
                + (f": {detail}" if detail else ".")
            )
        return Raster.load_png(dest)
    except subprocess.TimeoutExpired as exc:
        raise ScreenshotError("gnome-screenshot tardó demasiado.") from exc
    except OSError as exc:
        raise ScreenshotError(f"No se pudo ejecutar gnome-screenshot: {exc}") from exc
    finally:
        _remove_quiet(dest)


def _capture_with_gnome_shell() -> Optional[Raster]:
    dest = _temp_capture_path("gnome-shell")
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        result = bus.call_sync(
            "org.gnome.Shell.Screenshot",
            "/org/gnome/Shell/Screenshot",
            "org.gnome.Shell.Screenshot",
            "Screenshot",
            GLib.Variant("(bbs)", (False, False, dest)),
            GLib.VariantType.new("(bs)"),
            Gio.DBusCallFlags.NONE,
            HELPER_CAPTURE_TIMEOUT_S * 1000,
            None,
        )
        success, filename_used = result.unpack()
        path = filename_used or dest
        if not success or not os.path.isfile(path):
            raise ScreenshotError("org.gnome.Shell.Screenshot no devolvió la captura.")
        return Raster.load_png(path)
    except ScreenshotError:
        raise
    except GLib.Error as exc:
        message = exc.message if hasattr(exc, "message") else str(exc)
        raise ScreenshotError(
            f"org.gnome.Shell.Screenshot no está permitido: {message}"
        ) from exc
    finally:
        _remove_quiet(dest)


def _capture_with_portal() -> Raster:
    uri = _portal_screenshot_uri(_PORTAL_PARENT, _PORTAL_TIMEOUT_S)
    source = _path_from_uri(uri)
    if not source or not os.path.isfile(source):
        raise ScreenshotError("El portal de captura no devolvió un archivo PNG.")
    raster = Raster.load_png(source)
    folder = os.path.abspath(default_screenshot_dir())
    source_abs = os.path.abspath(source)
    if source_abs.startswith(folder + os.sep) or source_abs.startswith("/tmp/"):
        _remove_quiet(source)
    return raster


def _portal_screenshot_uri(parent_window: str, timeout_s: int) -> str:
    """Ask xdg-desktop-portal. D-Bus replies are handled on the GTK thread."""
    done = threading.Event()
    box = {"uri": None, "error": None, "subscription": None, "bus": None}

    def start_request():
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            box["bus"] = bus
            unique = bus.get_unique_name() or ""
            sender = unique[1:].replace(".", "_") if unique.startswith(":") else unique.replace(".", "_")
            token = "todo" + str(int(time.time() * 1000))
            request_path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"

            def on_response(_conn, _sender, _path, _iface, _signal, params):
                try:
                    response, results = params.unpack()
                    if int(response) != 0:
                        box["error"] = (
                            "La captura del portal se canceló o no se autorizó. "
                            + WAYLAND_PERMISSION_NOTICE
                        )
                    else:
                        uri = ""
                        if isinstance(results, dict):
                            uri = results.get("uri") or ""
                        if not uri:
                            box["error"] = "El portal de captura no devolvió la imagen."
                        else:
                            box["uri"] = uri
                except Exception as exc:  # noqa: BLE001
                    box["error"] = f"Respuesta inválida del portal de captura: {exc}"
                done.set()

            box["subscription"] = bus.signal_subscribe(
                "org.freedesktop.portal.Desktop",
                "org.freedesktop.portal.Request",
                "Response",
                request_path,
                None,
                Gio.DBusSignalFlags.NONE,
                on_response,
            )
            options = {
                "handle_token": GLib.Variant("s", token),
                "interactive": GLib.Variant("b", False),
                "modal": GLib.Variant("b", True),
            }
            bus.call(
                "org.freedesktop.portal.Desktop",
                "/org/freedesktop/portal/desktop",
                "org.freedesktop.portal.Screenshot",
                "Screenshot",
                GLib.Variant("(sa{sv})", (parent_window or "", options)),
                GLib.VariantType.new("(o)"),
                Gio.DBusCallFlags.NONE,
                15000,
                None,
                _portal_call_finished,
                box,
            )
        except Exception as exc:  # noqa: BLE001
            box["error"] = (
                f"No se pudo pedir la captura al portal de escritorio: {exc}. "
                + WAYLAND_PERMISSION_NOTICE
            )
            done.set()
        return False

    def _portal_call_finished(source, result, data):
        try:
            source.call_finish(result)
        except Exception as exc:  # noqa: BLE001
            if not done.is_set():
                data["error"] = (
                    f"No se pudo pedir la captura al portal de escritorio: {exc}. "
                    + WAYLAND_PERMISSION_NOTICE
                )
                done.set()

    if threading.current_thread() is threading.main_thread():
        start_request()
        deadline = time.time() + max(5, int(timeout_s))
        ctx = GLib.MainContext.default()
        while not done.is_set() and time.time() < deadline:
            while ctx.pending():
                ctx.iteration(False)
            time.sleep(0.02)
    else:
        GLib.idle_add(start_request)
        done.wait(max(5, int(timeout_s)))

    bus = box.get("bus")
    subscription = box.get("subscription")
    if bus is not None and subscription is not None:
        def cleanup():
            try:
                bus.signal_unsubscribe(subscription)
            except Exception:
                pass
            return False
        if threading.current_thread() is threading.main_thread():
            cleanup()
        else:
            GLib.idle_add(cleanup)

    if box["uri"]:
        return str(box["uri"])
    if not done.is_set():
        raise ScreenshotError(
            "El portal de captura no respondió. " + WAYLAND_PERMISSION_NOTICE
        )
    raise ScreenshotError(box["error"] or (
        "El portal de captura no devolvió la imagen. " + WAYLAND_PERMISSION_NOTICE
    ))


def _path_from_uri(uri: str) -> str:
    parsed = urlparse(uri)
    if parsed.scheme and parsed.scheme != "file":
        raise ScreenshotError("El portal devolvió una URI que no es un archivo local.")
    if parsed.scheme == "file":
        return unquote(parsed.path)
    return uri


def _temp_capture_path(prefix: str) -> str:
    folder = default_screenshot_dir()
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return os.path.join(folder, f".{prefix}-{stamp}.png")


def _remove_quiet(path: Optional[str]) -> None:
    if not path:
        return
    try:
        os.remove(path)
    except OSError:
        pass


def hide_windows(windows: Sequence) -> List[Tuple[object, bool]]:
    """Hide each window and remember whether it was visible."""
    state = []
    for window in windows:
        if window is None:
            continue
        visible = bool(window.get_visible())
        mapped = bool(window.get_mapped()) if hasattr(window, "get_mapped") else visible
        state.append((window, visible or mapped))
        if visible or mapped:
            window.hide()
    return state


def windows_still_mapped(state: Sequence[Tuple[object, bool]]) -> bool:
    for window, was_visible in state:
        if not was_visible or window is None:
            continue
        if hasattr(window, "get_mapped") and window.get_mapped():
            return True
        if hasattr(window, "get_visible") and window.get_visible():
            return True
    return False


def restore_windows(state: Sequence[Tuple[object, bool]]) -> None:
    for window, visible in state:
        if window is None:
            continue
        if visible:
            if hasattr(window, "show_all"):
                window.show_all()
            else:
                window.show()
        else:
            window.hide()
