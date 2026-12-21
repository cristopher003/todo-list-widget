"""Header bar with drag-to-move and theme/close buttons."""

from gi.repository import Gtk, Gdk


class HeaderBar(Gtk.EventBox):
    def __init__(self, window, on_close, on_theme_click, on_notifications_click=None, on_minimize=None):
        super().__init__()
        self._window = window
        self._dragging = False
        self._drag_start_x = 0
        self._drag_start_y = 0
        self._win_start_x = 0
        self._win_start_y = 0

        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK |
            Gdk.EventMask.BUTTON_RELEASE_MASK |
            Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.connect("button-press-event", self._on_press)
        self.connect("button-release-event", self._on_release)
        self.connect("motion-notify-event", self._on_motion)

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        box.set_margin_bottom(4)
        box.set_margin_top(2)

        title = Gtk.Label(label="TODO")
        title.get_style_context().add_class("header-label")
        box.pack_start(title, False, False, 0)

        if on_notifications_click:
            notif_btn = Gtk.Button(label="\U0001f514")
            notif_btn.get_style_context().add_class("close-btn")
            notif_btn.set_relief(Gtk.ReliefStyle.NONE)
            notif_btn.set_tooltip_text("Notificaciones")
            notif_btn.connect("clicked", on_notifications_click)
            box.pack_end(notif_btn, False, False, 0)

        theme_btn = Gtk.Button(label="\U0001f3a8")
        theme_btn.get_style_context().add_class("close-btn")
        theme_btn.set_relief(Gtk.ReliefStyle.NONE)
        theme_btn.set_tooltip_text("Cambiar tema")
        theme_btn.connect("clicked", on_theme_click)
        box.pack_end(theme_btn, False, False, 0)

        close_btn = Gtk.Button(label="\u2715")
        close_btn.get_style_context().add_class("close-btn")
        close_btn.set_relief(Gtk.ReliefStyle.NONE)
        close_btn.set_tooltip_text("Cerrar (salir)")
        close_btn.connect("clicked", on_close)
        box.pack_end(close_btn, False, False, 0)

        if on_minimize:
            min_btn = Gtk.Button(label="\u2500")
            min_btn.get_style_context().add_class("close-btn")
            min_btn.set_relief(Gtk.ReliefStyle.NONE)
            min_btn.set_tooltip_text("Minimizar")
            min_btn.connect("clicked", on_minimize)
            box.pack_end(min_btn, False, False, 0)

        self.add(box)

    def _on_press(self, widget, event):
        if event.button == 1:
            cancel = getattr(self._window, "_cancel_recover_timeout", None)
            if cancel:
                cancel()
            self._dragging = True
            self._drag_start_x = event.x_root
            self._drag_start_y = event.y_root
            self._win_start_x, self._win_start_y = self._window.get_position()
            return True
        return False

    def _on_release(self, widget, event):
        if self._dragging:
            self._dragging = False
            self._window.save_position()
        return False

    def _on_motion(self, widget, event):
        if self._dragging:
            self._window.move(
                self._win_start_x + int(event.x_root - self._drag_start_x),
                self._win_start_y + int(event.y_root - self._drag_start_y),
            )
            return True
        return False
