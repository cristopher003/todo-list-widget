"""Per-task reminder editor dialog."""

from gi.repository import Gtk


PRESET_MINUTES = [
    (15, "15 minutos antes"),
    (30, "30 minutos antes"),
    (60, "1 hora antes"),
    (120, "2 horas antes"),
    (360, "6 horas antes"),
    (1440, "1 día antes"),
]


class TaskReminderDialog(Gtk.Dialog):
    def __init__(self, parent, task, on_save):
        super().__init__(
            title="Recordatorios",
            transient_for=parent,
            modal=True,
        )
        self._task = task
        self._on_save = on_save
        self.set_default_size(280, 300)
        self.add_button("Cerrar", Gtk.ResponseType.CLOSE)

        box = self.get_content_area()
        box.set_margin_start(12)
        box.set_margin_end(12)
        box.set_margin_top(8)
        box.set_margin_bottom(8)
        box.set_spacing(6)

        # Task name
        title = Gtk.Label(xalign=0)
        title.set_markup(f"<b>{_escape(task.text)}</b>")
        title.set_ellipsize(3)  # PANGO_ELLIPSIZE_END
        box.pack_start(title, False, False, 0)

        if not task.due:
            no_due = Gtk.Label(label="Esta tarea no tiene fecha de vencimiento.", xalign=0)
            no_due.set_line_wrap(True)
            box.pack_start(no_due, False, False, 4)

        box.pack_start(Gtk.Separator(), False, False, 4)

        # Existing reminders
        self._reminders_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.pack_start(self._reminders_box, False, False, 0)
        self._rebuild_reminders()

        box.pack_start(Gtk.Separator(), False, False, 4)

        # Add reminder
        add_label = Gtk.Label(label="Agregar recordatorio:", xalign=0)
        box.pack_start(add_label, False, False, 0)

        add_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._minutes_spin = Gtk.SpinButton.new_with_range(5, 10080, 5)
        self._minutes_spin.set_value(60)
        add_box.pack_start(self._minutes_spin, False, False, 0)
        add_box.pack_start(Gtk.Label(label="min antes"), False, False, 0)

        add_btn = Gtk.Button(label="+")
        add_btn.set_tooltip_text("Agregar")
        add_btn.connect("clicked", self._on_add)
        add_box.pack_end(add_btn, False, False, 0)
        box.pack_start(add_box, False, False, 0)

        # Quick presets
        presets_box = Gtk.FlowBox()
        presets_box.set_selection_mode(Gtk.SelectionMode.NONE)
        presets_box.set_max_children_per_line(3)
        for mins, label in PRESET_MINUTES:
            btn = Gtk.Button(label=label)
            btn.get_style_context().add_class("small-btn")
            btn.connect("clicked", lambda b, m=mins: self._add_reminder(m))
            presets_box.add(btn)
        box.pack_start(presets_box, False, False, 0)

        self.connect("response", lambda d, r: self.destroy())
        self.show_all()

    def _rebuild_reminders(self):
        for child in self._reminders_box.get_children():
            child.destroy()

        reminders = self._task.reminders or []
        if not reminders:
            lbl = Gtk.Label(label="Sin recordatorios", xalign=0)
            lbl.get_style_context().add_class("stats-label")
            self._reminders_box.pack_start(lbl, False, False, 0)
        else:
            for i, reminder in enumerate(reminders):
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
                mins = reminder.get("minutes_before", 60)
                fired = reminder.get("fired", False)
                text = _format_minutes(mins)
                if fired:
                    text += " (enviado)"
                lbl = Gtk.Label(label=text, xalign=0)
                row.pack_start(lbl, True, True, 0)

                del_btn = Gtk.Button(label="✕")
                del_btn.get_style_context().add_class("close-btn")
                del_btn.connect("clicked", lambda b, idx=i: self._remove_reminder(idx))
                row.pack_end(del_btn, False, False, 0)

                self._reminders_box.pack_start(row, False, False, 0)

        self._reminders_box.show_all()

    def _on_add(self, btn):
        mins = int(self._minutes_spin.get_value())
        self._add_reminder(mins)

    def _add_reminder(self, minutes):
        if self._task.reminders is None:
            self._task.reminders = []
        # Avoid duplicates
        existing = {r.get("minutes_before") for r in self._task.reminders}
        if minutes not in existing:
            self._task.reminders.append({
                "minutes_before": minutes,
                "fired": False,
            })
            self._on_save()
            self._rebuild_reminders()

    def _remove_reminder(self, index):
        if self._task.reminders and 0 <= index < len(self._task.reminders):
            del self._task.reminders[index]
            if not self._task.reminders:
                self._task.reminders = None
            self._on_save()
            self._rebuild_reminders()


def _escape(text):
    return (text
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;"))


def _format_minutes(mins):
    if mins >= 1440:
        days = mins // 1440
        return f"{days} día{'s' if days != 1 else ''} antes"
    elif mins >= 60:
        hours = mins // 60
        return f"{hours} hora{'s' if hours != 1 else ''} antes"
    else:
        return f"{mins} min antes"
