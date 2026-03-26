"""Task list display with sorting, filtering, and inline editing."""

from datetime import date, timedelta

from gi.repository import Gtk, Gdk, GLib, Pango

from ..constants import PRIORITIES, DEFAULT_FOLDER
from ..models import format_due


class TaskListView(Gtk.ScrolledWindow):
    def __init__(self, task_store, theme_manager, on_toggle, on_edit, on_context_menu):
        super().__init__()
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.set_min_content_height(100)
        self.set_vexpand(True)

        self._store = task_store
        self._theme = theme_manager
        self._on_toggle = on_toggle
        self._on_edit = on_edit
        self._on_context_menu = on_context_menu

        self._listbox = Gtk.ListBox()
        self._listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.add(self._listbox)

    def rebuild(self, folder: str, priority_filter: str):
        for child in self._listbox.get_children():
            self._listbox.remove(child)

        theme = self._theme.current
        for real_index, task in self._store.sorted_with_indices():
            if task.folder != folder:
                continue
            if priority_filter != "all" and task.priority != priority_filter:
                continue

            row = Gtk.ListBoxRow()
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)

            prio_label = Gtk.Label(label=PRIORITIES[task.priority]["label"])
            prio_label.get_style_context().add_class(f"priority-{task.priority}")
            row_box.pack_start(prio_label, False, False, 2)

            check = Gtk.CheckButton(label=task.text)
            check.set_active(task.done)
            check.connect("toggled", self._handle_toggle, real_index)
            self._apply_strikethrough(check, task.done)
            row_box.pack_start(check, True, True, 0)

            due_text = format_due(task.due, theme)
            if due_text:
                due_lbl = Gtk.Label()
                due_lbl.set_markup(due_text)
                row_box.pack_end(due_lbl, False, False, 4)

            row.add(row_box)
            row.connect("button-press-event", self._handle_click, real_index)
            self._listbox.add(row)

        self._listbox.show_all()

    def _handle_toggle(self, check, index):
        self._apply_strikethrough(check, check.get_active())
        self._on_toggle(index, check.get_active())

    def _handle_click(self, widget, event, index):
        if event.button == 1 and event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
            self._start_edit(index)
            return True
        if event.button == 3:
            self._on_context_menu(event, index)
            return True
        return False

    def _start_edit(self, index):
        tasks = self._store.tasks
        if index >= len(tasks):
            return
        task = tasks[index]
        for row in self._listbox.get_children():
            row_box = row.get_child()
            if row_box is None:
                continue
            for child in row_box.get_children():
                if isinstance(child, Gtk.CheckButton) and child.get_label() == task.text:
                    for c in row_box.get_children():
                        row_box.remove(c)
                    edit_entry = Gtk.Entry()
                    edit_entry.set_text(task.text)
                    edit_entry.connect("activate", self._finish_edit, index)
                    edit_entry.connect("focus-out-event", lambda e, ev: GLib.idle_add(self._on_edit))
                    edit_entry.connect("key-press-event",
                                       lambda e, ev: self._on_edit() or True if ev.keyval == Gdk.KEY_Escape else False)
                    row_box.pack_start(edit_entry, True, True, 0)
                    row_box.show_all()
                    edit_entry.grab_focus()
                    edit_entry.select_region(0, -1)
                    return

    def _finish_edit(self, entry, index):
        new_text = entry.get_text().strip()
        tasks = self._store.tasks
        if new_text and index < len(tasks):
            tasks[index].text = new_text
            self._store.save()
        self._on_edit()

    @staticmethod
    def _apply_strikethrough(check, done):
        label = check.get_child()
        if label is None:
            return
        attrs = Pango.AttrList()
        if done:
            attrs.insert(Pango.attr_strikethrough_new(True))
            attrs.insert(Pango.attr_foreground_new(0x8888, 0x8888, 0x8888))
        label.set_attributes(attrs)
