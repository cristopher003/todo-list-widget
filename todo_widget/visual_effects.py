"""Visual notification effects — CSS pulse/blink via GLib timers."""

from gi.repository import Gtk, Gdk, GLib


NOTIFICATION_CSS = b"""
.notification-pulse {
    background-color: rgba(255, 180, 50, 0.15);
    transition: background-color 300ms ease;
}
"""


class VisualEffectController:
    def __init__(self):
        self._provider = Gtk.CssProvider()
        self._provider.load_from_data(NOTIFICATION_CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self._provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1,
        )
        self._active_sources = []
        self._pulse_task_callback = None

    def set_pulse_task_callback(self, callback):
        """Set callback(task) -> widget, used to find the widget for a task."""
        self._pulse_task_callback = callback

    def pulse_widget(self, widget, duration_ms=3000):
        if widget is None:
            return
        ctx = widget.get_style_context()
        toggle_count = [0]
        max_toggles = max(2, duration_ms // 500)

        def _toggle():
            if toggle_count[0] >= max_toggles:
                ctx.remove_class("notification-pulse")
                return False
            if toggle_count[0] % 2 == 0:
                ctx.add_class("notification-pulse")
            else:
                ctx.remove_class("notification-pulse")
            toggle_count[0] += 1
            return True

        source_id = GLib.timeout_add(500, _toggle)
        self._active_sources.append(source_id)

    def pulse_task(self, task):
        if self._pulse_task_callback:
            widget = self._pulse_task_callback(task)
            if widget:
                self.pulse_widget(widget)

    def pulse_header(self, header_widget, duration_ms=3000):
        self.pulse_widget(header_widget, duration_ms)

    def stop_all(self):
        for source_id in self._active_sources:
            try:
                GLib.source_remove(source_id)
            except Exception:
                pass
        self._active_sources.clear()
