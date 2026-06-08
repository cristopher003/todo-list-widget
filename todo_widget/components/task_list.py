"""Task list display with sorting, filtering, and inline editing."""

from datetime import date
from typing import Optional

from gi.repository import Gtk, Gdk, GLib, Pango

from ..constants import PRIORITIES, DEFAULT_FOLDER, TODAY_FOLDER
from ..models import format_due


def is_today_task(task) -> bool:
    """Return True if task.due is today or overdue (due <= today).

    Returns False for tasks with no due date, None, empty string,
    or an unparseable / invalid date string.
    """
    if not task.due:
        return False
    try:
        # Validate that it's a real ISO date before comparing
        date.fromisoformat(task.due)
        return task.due <= date.today().isoformat()
    except (TypeError, AttributeError, ValueError):
        return False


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
        self._listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.add(self._listbox)

    def rebuild(self, folder: str, priority_filter: str, search_query: str = ""):
        for child in self._listbox.get_children():
            self._listbox.remove(child)

        theme = self._theme.current
        is_today_mode = folder == TODAY_FOLDER

        for real_index, task in self._store.sorted_with_indices():
            # --- Folder filter ---
            if is_today_mode:
                if not is_today_task(task):
                    continue
            else:
                if task.folder != folder:
                    continue

            # --- Priority filter ---
            if priority_filter != "all" and task.priority != priority_filter:
                continue

            # --- Search filter (composable) ---
            if search_query and search_query.lower() not in task.text.lower():
                continue

            row = Gtk.ListBoxRow()
            # Store real index on the row for later lookup
            row.real_index = real_index

            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)

            prio_label = Gtk.Label(label=PRIORITIES[task.priority]["label"])
            prio_label.get_style_context().add_class(f"priority-{task.priority}")
            row_box.pack_start(prio_label, False, False, 2)

            check = Gtk.CheckButton(label=task.text)
            check.set_active(task.done)
            check.connect("toggled", self._handle_toggle, real_index)
            self._apply_strikethrough(check, task.done)
            check_lbl = check.get_child()
            if check_lbl:
                check_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                check_lbl.set_max_width_chars(38)
            row_box.pack_start(check, True, True, 0)

            due_text = format_due(task.due, theme)
            if due_text:
                due_lbl = Gtk.Label()
                due_lbl.set_markup(due_text)
                row_box.pack_end(due_lbl, False, False, 4)

            if task.notes:
                note_lbl = Gtk.Label(label="📋")
                note_lbl.get_style_context().add_class("note-indicator")
                preview = task.notes[:80] + ("…" if len(task.notes) > 80 else "")
                note_lbl.set_tooltip_text(preview)
                row_box.pack_end(note_lbl, False, False, 0)

            row.add(row_box)
            row.connect("button-press-event", self._handle_click, real_index)
            self._listbox.add(row)

        self._listbox.show_all()

    def get_selected_index(self) -> Optional[int]:
        """Return the real_index of the selected task, or None if nothing is selected."""
        row = self._listbox.get_selected_row()
        if row is None:
            return None
        return getattr(row, "real_index", None)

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
        # Find the row whose real_index matches (not by task.text)
        for row in self._listbox.get_children():
            if getattr(row, "real_index", None) != index:
                continue
            row_box = row.get_child()
            if row_box is None:
                continue
            for c in row_box.get_children():
                row_box.remove(c)
            edit_entry = Gtk.Entry()
            edit_entry.set_text(tasks[index].text)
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
