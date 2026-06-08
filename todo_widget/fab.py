"""Floating action button — small circular icon that expands to the full widget."""

import math

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gtk, Gdk, Pango, PangoCairo

from .constants import FAB_SIZE


class FloatingIcon(Gtk.Window):
    def __init__(self, config, theme_manager, task_store, on_click):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._config = config
        self._theme = theme_manager
        self._tasks = task_store
        self._on_click = on_click
        self._pending_count = 0

        self._dragging = False
        self._drag_start_x = 0
        self._drag_start_y = 0
        self._win_start_x = 0
        self._win_start_y = 0
        self._drag_distance = 0

        self._setup_window()

    def _setup_window(self):
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_keep_above(True)
        self.set_title("TODO Widget")
        self.set_wmclass("todo-widget", "TODO Widget")
        self.set_resizable(False)
        self.set_default_size(FAB_SIZE, FAB_SIZE)
        self.set_size_request(FAB_SIZE, FAB_SIZE)
        self.stick()

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.set_app_paintable(True)

        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK |
            Gdk.EventMask.BUTTON_RELEASE_MASK |
            Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.connect("draw", self._on_draw)
        self.connect("button-press-event", self._on_press)
        self.connect("button-release-event", self._on_release)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("realize", self._on_realize)

    def _on_realize(self, widget):
        cursor = Gdk.Cursor.new_from_name(self.get_display(), "pointer")
        self.get_window().set_cursor(cursor)

    # --- Drawing ---

    def _on_draw(self, widget, cr):
        t = self._theme.current
        r, g, b, _ = t["bg"]

        # Circle background
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(r, g, b, 0.95)
        half = FAB_SIZE / 2
        cr.arc(half, half, half, 0, 2 * math.pi)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)

        # Icon text
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription("Sans 20"))
        layout.set_text("\u2611", -1)
        ink, logical = layout.get_pixel_extents()
        tx = (FAB_SIZE - logical.width) / 2 - logical.x
        ty = (FAB_SIZE - logical.height) / 2 - logical.y
        cr.move_to(tx, ty)
        cr.set_source_rgba(1, 1, 1, 0.9)
        PangoCairo.show_layout(cr, layout)

        # Badge
        if self._pending_count > 0:
            self._draw_badge(cr)

        return True

    def _draw_badge(self, cr):
        badge_r = 10
        bx = FAB_SIZE - badge_r - 2
        by = badge_r + 2

        # Red circle
        cr.set_source_rgba(0.9, 0.2, 0.2, 1.0)
        cr.arc(bx, by, badge_r, 0, 2 * math.pi)
        cr.fill()

        # Count text
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription("Sans Bold 8"))
        text = str(self._pending_count) if self._pending_count < 100 else "99+"
        layout.set_text(text, -1)
        ink, logical = layout.get_pixel_extents()
        tx = bx - logical.width / 2 - logical.x
        ty = by - logical.height / 2 - logical.y
        cr.move_to(tx, ty)
        cr.set_source_rgba(1, 1, 1, 1)
        PangoCairo.show_layout(cr, layout)

    # --- Drag / Click ---

    def _on_press(self, widget, event):
        if event.button == 1:
            self._dragging = True
            self._drag_start_x = event.x_root
            self._drag_start_y = event.y_root
            self._win_start_x, self._win_start_y = self.get_position()
            self._drag_distance = 0
            return True
        return False

    def _on_motion(self, widget, event):
        if self._dragging:
            dx = event.x_root - self._drag_start_x
            dy = event.y_root - self._drag_start_y
            self._drag_distance = max(self._drag_distance, abs(dx) + abs(dy))
            self.move(
                self._win_start_x + int(dx),
                self._win_start_y + int(dy),
            )
            return True
        return False

    def _on_release(self, widget, event):
        if self._dragging:
            self._dragging = False
            if self._drag_distance < 5:
                self._on_click()
            else:
                self._save_position()
            return True
        return False

    # --- Position ---

    def position_window(self):
        x = self._config.get("fab_x")
        y = self._config.get("fab_y")
        if x is not None and y is not None:
            self._clamp_and_move(x, y)
        else:
            display = Gdk.Display.get_default()
            monitor = display.get_primary_monitor() or display.get_monitor(0)
            geo = monitor.get_geometry()
            self.move(
                geo.x + geo.width - FAB_SIZE - 30,
                geo.y + geo.height - FAB_SIZE - 60,
            )

    def _clamp_and_move(self, x, y):
        display = Gdk.Display.get_default()
        n = display.get_n_monitors()
        for i in range(n):
            geo = display.get_monitor(i).get_geometry()
            if (geo.x <= x < geo.x + geo.width and
                    geo.y <= y < geo.y + geo.height):
                self.move(x, y)
                return
        self._config.update({"fab_x": None, "fab_y": None})
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        geo = monitor.get_geometry()
        self.move(
            geo.x + geo.width - FAB_SIZE - 30,
            geo.y + geo.height - FAB_SIZE - 60,
        )

    def _save_position(self):
        x, y = self.get_position()
        self._config.update({"fab_x": x, "fab_y": y})

    # --- Badge ---

    def update_badge(self):
        self._pending_count = sum(1 for t in self._tasks.tasks if not t.done)
        self.queue_draw()
