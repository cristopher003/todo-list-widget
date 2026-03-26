"""Task input area: priority selector, text entry, due date."""

from gi.repository import Gtk


class TaskEntryBar(Gtk.Box):
    def __init__(self, on_add):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self._on_add = on_add

        add_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)

        self._priority_combo = Gtk.ComboBoxText()
        for pid, label in [("none", "\u25cb"), ("low", "\U0001f7e2"), ("medium", "\U0001f7e0"), ("high", "\U0001f534")]:
            self._priority_combo.append(pid, label)
        self._priority_combo.set_active(0)
        add_box.pack_start(self._priority_combo, False, False, 0)

        self._entry = Gtk.Entry()
        self._entry.set_placeholder_text("Agregar tarea...")
        self._entry.connect("activate", self._on_activate)
        add_box.pack_start(self._entry, True, True, 0)
        self.pack_start(add_box, False, False, 4)

        due_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        due_lbl = Gtk.Label(label="Fecha:")
        due_lbl.get_style_context().add_class("stats-label")
        due_box.pack_start(due_lbl, False, False, 0)

        self._due_entry = Gtk.Entry()
        self._due_entry.set_placeholder_text("hoy / mañana / dd/mm")
        self._due_entry.set_width_chars(18)
        due_box.pack_start(self._due_entry, True, True, 0)
        self.pack_start(due_box, False, False, 2)

    def _on_activate(self, entry):
        text = self._entry.get_text().strip()
        if not text:
            return
        priority = self._priority_combo.get_active_id() or "none"
        due_text = self._due_entry.get_text().strip()
        self._on_add(text, priority, due_text)
        self.clear()

    def clear(self):
        self._entry.set_text("")
        self._due_entry.set_text("")
        self._priority_combo.set_active(0)

    def focus(self):
        self._entry.grab_focus()
