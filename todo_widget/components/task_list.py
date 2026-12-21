"""Task list display with sorting, filtering, and inline editing."""

from typing import Optional

from gi.repository import Gtk, Gdk, GLib, Pango

from ..constants import PRIORITIES, TODAY_FOLDER
from ..models import format_due, is_today_task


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

    def visible_items(self, folder: str, priority_filter: str, search_query: str = ""):
        """Tasks the list should show, in display order.

        Uses TaskStore.search_tasks (text + short detail). Folder / Today
        scoping stays in the list, matching the previous UI behaviour.
        """
        is_today_mode = folder == TODAY_FOLDER
        matched = self._store.search_tasks(search_query)
        items = []
        for real_index, task in matched:
            if is_today_mode:
                if not is_today_task(task):
                    continue
            elif task.folder != folder:
                continue
            if priority_filter != "all" and task.priority != priority_filter:
                continue
            items.append((real_index, task))
        items.sort(key=lambda pair: pair[1].sort_key)
        return items

    def rebuild(self, folder: str, priority_filter: str, search_query: str = ""):
        for child in self._listbox.get_children():
            self._listbox.remove(child)

        theme = self._theme.current
        for real_index, task in self.visible_items(folder, priority_filter, search_query):
            self._listbox.add(self._make_row(real_index, task, theme))

        self._listbox.show_all()
        for row in self._listbox.get_children():
            idx = self._index_for_row(row)
            if idx is None or idx >= len(self._store.tasks):
                continue
            note_lbl = getattr(row, "_note_lbl", None)
            if note_lbl is not None:
                self._apply_note_indicator(note_lbl, self._store.tasks[idx])

    def try_refresh_in_place(self, folder: str, priority_filter: str, search_query: str = "") -> bool:
        """Update existing rows if the visible order is unchanged. Else False."""
        items = self.visible_items(folder, priority_filter, search_query)
        rows = self._listbox.get_children()
        current_ids = [getattr(row, "task_id", None) for row in rows]
        expected_ids = [task.id for _, task in items]
        if current_ids != expected_ids:
            return False
        theme = self._theme.current
        for row, (real_index, task) in zip(rows, items):
            self._apply_task_to_row(row, real_index, task, theme)
        return True

    def row_for_task(self, task):
        task_id = getattr(task, "id", None)
        if not task_id:
            return None
        for row in self._listbox.get_children():
            if getattr(row, "task_id", None) == task_id:
                return row
        return None

    def get_selected_index(self) -> Optional[int]:
        """Return the real_index of the selected task, or None if nothing is selected."""
        row = self._listbox.get_selected_row()
        if row is None:
            return None
        return getattr(row, "real_index", None)

    def _make_row(self, real_index, task, theme):
        row = Gtk.ListBoxRow()
        row.real_index = real_index
        row.task_id = task.id

        row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)

        prio_label = Gtk.Label(label=PRIORITIES[task.priority]["label"])
        prio_label.get_style_context().add_class(f"priority-{task.priority}")
        row_box.pack_start(prio_label, False, False, 2)
        row._prio_label = prio_label

        check = Gtk.CheckButton(label=task.text)
        check.set_active(task.done)
        check.connect("toggled", self._handle_toggle, row)
        self._apply_strikethrough(check, task.done)
        check_lbl = check.get_child()
        if check_lbl:
            check_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            check_lbl.set_max_width_chars(38)
        row_box.pack_start(check, True, True, 0)
        row._check = check

        due_lbl = Gtk.Label()
        due_text = format_due(task.due, theme)
        if due_text:
            due_lbl.set_markup(due_text)
        row_box.pack_end(due_lbl, False, False, 4)
        row._due_lbl = due_lbl

        note_lbl = Gtk.Label(label="📋")
        note_lbl.get_style_context().add_class("note-indicator")
        row_box.pack_end(note_lbl, False, False, 0)
        row._note_lbl = note_lbl
        self._apply_note_indicator(note_lbl, task)

        row.add(row_box)
        row.connect("button-press-event", self._handle_click, row)
        return row

    def _apply_task_to_row(self, row, real_index, task, theme):
        row.real_index = real_index
        row.task_id = task.id
        prio_label = getattr(row, "_prio_label", None)
        if prio_label is not None:
            for pid in PRIORITIES:
                prio_label.get_style_context().remove_class(f"priority-{pid}")
            prio_label.set_text(PRIORITIES[task.priority]["label"])
            prio_label.get_style_context().add_class(f"priority-{task.priority}")
        check = getattr(row, "_check", None)
        if check is not None:
            if check.get_active() != task.done:
                check.set_active(task.done)
            check.set_label(task.text)
            self._apply_strikethrough(check, task.done)
        due_lbl = getattr(row, "_due_lbl", None)
        if due_lbl is not None:
            due_text = format_due(task.due, theme)
            due_lbl.set_markup(due_text or "")
        note_lbl = getattr(row, "_note_lbl", None)
        if note_lbl is not None:
            self._apply_note_indicator(note_lbl, task)

    @staticmethod
    def _apply_note_indicator(note_lbl, task):
        if task.notes:
            note_lbl.show()
            preview = task.notes[:80] + ("…" if len(task.notes) > 80 else "")
            note_lbl.set_tooltip_text(preview)
        else:
            note_lbl.hide()
            note_lbl.set_tooltip_text("")

    def _index_for_row(self, row) -> Optional[int]:
        task_id = getattr(row, "task_id", None)
        idx = self._store.index_of_id(task_id) if task_id else None
        if idx is not None:
            return idx
        return getattr(row, "real_index", None)

    def _handle_toggle(self, check, row):
        self._apply_strikethrough(check, check.get_active())
        index = self._index_for_row(row)
        if index is None:
            return
        self._on_toggle(index, check.get_active())

    def _handle_click(self, widget, event, row):
        index = self._index_for_row(row)
        if index is None:
            return False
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
        task_id = tasks[index].id
        for row in self._listbox.get_children():
            if getattr(row, "task_id", None) != task_id:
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
