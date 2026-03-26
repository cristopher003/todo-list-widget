"""Pomodoro timer display and controls."""

from gi.repository import Gtk


class PomodoroBar(Gtk.Box):
    def __init__(self, timer, on_start, on_stop):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._timer = timer
        self.set_margin_top(6)
        self.set_margin_bottom(4)

        self.pack_start(Gtk.Label(label="\U0001f345"), False, False, 0)

        self._time_label = Gtk.Label(label="25:00")
        self._time_label.get_style_context().add_class("pomodoro-label")
        self._time_label.get_style_context().add_class("pomodoro-idle")
        self.pack_start(self._time_label, False, False, 0)

        self._status_label = Gtk.Label()
        self._status_label.get_style_context().add_class("stats-label")
        self.pack_start(self._status_label, False, False, 4)

        for label, handler in [("\u25a0", on_stop), ("\u25b6", on_start)]:
            btn = Gtk.Button(label=label)
            btn.get_style_context().add_class("small-btn")
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.connect("clicked", handler)
            self.pack_end(btn, False, False, 0)

        self._cycles_label = Gtk.Label(label="")
        self._cycles_label.get_style_context().add_class("stats-label")
        self.pack_end(self._cycles_label, False, False, 4)

    def update_display(self):
        self._time_label.set_text(self._timer.format_time())
        ctx = self._time_label.get_style_context()
        for cls in ("pomodoro-work", "pomodoro-break", "pomodoro-idle"):
            ctx.remove_class(cls)
        if self._timer.is_work:
            ctx.add_class("pomodoro-work")
            self._status_label.set_text("enfocado")
        else:
            ctx.add_class("pomodoro-break")
            self._status_label.set_text("descanso")
        if self._timer.cycles > 0:
            self._cycles_label.set_text(f"#{self._timer.cycles}")

    def reset_display(self):
        self._time_label.set_text("25:00")
        ctx = self._time_label.get_style_context()
        for cls in ("pomodoro-work", "pomodoro-break"):
            ctx.remove_class(cls)
        ctx.add_class("pomodoro-idle")
        self._status_label.set_text("")
        self._cycles_label.set_text("")
