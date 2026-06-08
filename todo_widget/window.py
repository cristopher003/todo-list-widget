"""Main window — orchestrates components, delegates to stores."""

from datetime import date, timedelta

import cairo
from gi.repository import Gtk, Gdk, GLib

from .constants import (
    DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT,
    DEFAULT_FOLDER, TODAY_FOLDER, PRIORITIES, NOTES_FILE,
)
from .models import Task, parse_due
from .persistence import NoteStore
from .notify import notify
from .notification_scheduler import NotificationScheduler
from .pomodoro import PomodoroTimer
from .themes import THEMES
from .visual_effects import VisualEffectController

from .components.header import HeaderBar
from .components.filter_bar import FilterBar
from .components.pomodoro_bar import PomodoroBar
from .components.task_entry import TaskEntryBar
from .components.task_list import TaskListView
from .components.folder_bar import FolderBar
from .components.notification_settings import NotificationSettingsDialog
from .components.task_reminder_popover import TaskReminderDialog
from .components.notes_panel import NotesPanel


class TodoWidget(Gtk.Window):
    def __init__(self, config, task_store, theme_manager, on_minimize=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._config = config
        self._tasks = task_store
        self._theme = theme_manager
        self._on_minimize = on_minimize
        self._filter_priority = "all"
        self._current_folder = config.get("current_folder", DEFAULT_FOLDER)
        self._notes_visible = False
        self._search_query = ""

        self._setup_window()
        self._theme.apply()

        self._pomodoro = PomodoroTimer(
            on_tick=self._on_pomo_tick,
            on_finish=self._on_pomo_finish,
        )

        self._visual_fx = VisualEffectController()
        self._notif_scheduler = NotificationScheduler(
            task_store=self._tasks,
            config_store=self._config,
            visual_fn=self._visual_fx,
        )

        # Notes
        self._notes = NoteStore(NOTES_FILE)

        self._build_ui()
        self._position_window()
        self._notif_scheduler.start()

        # Keyboard shortcut for notes toggle
        self.connect("key-press-event", self._on_key_press)

    # --- Window setup ---

    def _setup_window(self):
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_keep_above(True)
        self.set_title("TODO Widget")
        self.set_wmclass("todo-widget", "TODO Widget")
        self.set_focus_on_map(False)
        self.set_accept_focus(True)
        self.stick()

        self.set_default_size(
            self._config.get("width", DEFAULT_WIDTH),
            self._config.get("height", DEFAULT_HEIGHT),
        )
        self.set_size_request(MIN_WIDTH, MIN_HEIGHT)

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.set_app_paintable(True)
        self.connect("draw", self._on_draw)
        self.connect("map-event", self._on_map)

    def _on_draw(self, widget, cr):
        t = self._theme.current
        cr.set_source_rgba(*t["bg"])
        cr.set_operator(cairo.OPERATOR_SOURCE)
        w, h = self.get_size()
        r = 12
        cr.new_sub_path()
        cr.arc(w - r, r, r, -0.5 * 3.14159, 0)
        cr.arc(w - r, h - r, r, 0, 0.5 * 3.14159)
        cr.arc(r, h - r, r, 0.5 * 3.14159, 3.14159)
        cr.arc(r, r, r, 3.14159, 1.5 * 3.14159)
        cr.close_path()
        cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)
        return False

    def _position_window(self):
        x = self._config.get("x")
        y = self._config.get("y")
        if x is not None and y is not None:
            self.move(x, y)
        else:
            display = Gdk.Display.get_default()
            monitor = display.get_primary_monitor() or display.get_monitor(0)
            geo = monitor.get_geometry()
            w, h = self.get_size()
            self.move(geo.x + geo.width - w - 20, geo.y + geo.height - h - 60)

    def save_position(self):
        x, y = self.get_position()
        w, h = self.get_size()
        self._config.update({"x": x, "y": y, "width": w, "height": h})

    def _on_map(self, widget, event):
        GLib.timeout_add(500, self._recover_window)
        return False

    def _recover_window(self):
        if self.get_window():
            self.set_keep_above(True)
            self._position_window()
            self.resize(
                self._config.get("width", DEFAULT_WIDTH),
                self._config.get("height", DEFAULT_HEIGHT),
            )
        return False

    # --- Resize ---

    def _on_resize_press(self, widget, event):
        if event.button == 1:
            self._resizing = True
            self._resize_start_x = int(event.x_root)
            self._resize_start_y = int(event.y_root)
            w, h = self.get_size()
            self._resize_start_w = w
            self._resize_start_h = h
            return True
        return False

    def _on_resize_motion(self, widget, event):
        if not getattr(self, '_resizing', False):
            return False
        dx = int(event.x_root) - self._resize_start_x
        dy = int(event.y_root) - self._resize_start_y
        new_w = max(MIN_WIDTH, self._resize_start_w + dx)
        new_h = max(MIN_HEIGHT, self._resize_start_h + dy)
        self.resize(new_w, new_h)
        return True

    def _on_resize_release(self, widget, event):
        if getattr(self, '_resizing', False):
            self._resizing = False
            self.save_position()
            return True
        return False

    # --- Build UI ---

    def _build_ui(self):
        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        main_box.set_margin_start(12)
        main_box.set_margin_end(12)
        main_box.set_margin_top(10)
        main_box.set_margin_bottom(10)
        self.add(main_box)

        # Header
        self._header = HeaderBar(
            self, lambda b: self.hide(), self._show_theme_menu,
            on_notifications_click=self._show_notification_settings,
            on_minimize=lambda b: self._on_minimize() if self._on_minimize else self.hide(),
        )
        main_box.pack_start(self._header, False, False, 0)

        # Notes toggle button
        notes_toggle_btn = Gtk.ToggleButton(label="\U0001f4dd")
        notes_toggle_btn.set_tooltip_text("Notas (Ctrl+Shift+N)")
        notes_toggle_btn.connect("toggled", self._on_notes_toggle)
        # Get header box and pack the toggle button
        header_box = self._header.get_child()
        if header_box:
            # Insert after title
            title_label = header_box.get_children()[0]
            header_box.reorder_child(title_label, 0)
            header_box.pack_start(notes_toggle_btn, False, False, 4)

        # Stats
        stats_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        stats_box.set_margin_bottom(4)
        self._stats_label = Gtk.Label()
        self._stats_label.get_style_context().add_class("stats-label")
        stats_box.pack_start(self._stats_label, False, False, 0)
        main_box.pack_start(stats_box, False, False, 0)

        self._progress_bar = Gtk.ProgressBar()
        self._progress_bar.get_style_context().add_class("progress-bar")
        main_box.pack_start(self._progress_bar, False, False, 2)

        # Pomodoro
        self._pomo_bar = PomodoroBar(
            self._pomodoro, self._on_pomo_start, self._on_pomo_stop,
        )
        main_box.pack_start(self._pomo_bar, False, False, 0)
        main_box.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 2)

        # Folders
        self._folder_bar = FolderBar(
            on_select=self._on_folder_select,
            on_add=self._on_folder_add,
            on_rename=self._on_folder_rename,
            on_delete=self._on_folder_delete,
        )
        main_box.pack_start(self._folder_bar, False, False, 0)

        # Search
        self._search_entry = Gtk.SearchEntry()
        self._search_entry.set_placeholder_text("Buscar tareas... (Ctrl+F)")
        self._search_entry.connect("search-changed", self._on_search_changed)
        main_box.pack_start(self._search_entry, False, False, 2)

        # Filters
        self._filter_bar = FilterBar(on_filter_change=self._on_filter_change)
        main_box.pack_start(self._filter_bar, False, False, 0)

        # Task list
        self._task_list = TaskListView(
            self._tasks, self._theme,
            on_toggle=self._on_task_toggle,
            on_edit=self._refresh,
            on_context_menu=self._show_task_menu,
        )
        main_box.pack_start(self._task_list, True, True, 4)

        # Task entry
        self._task_entry = TaskEntryBar(on_add=self._on_add_task)
        main_box.pack_start(self._task_entry, False, False, 0)

        # Bottom
        bottom_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self._remove_btn = Gtk.Button(label="Limpiar completadas")
        self._remove_btn.get_style_context().add_class("remove-btn")
        self._remove_btn.connect("clicked", lambda b: self._on_remove_completed())
        bottom_box.pack_start(self._remove_btn, True, True, 0)

        resize_grip = Gtk.EventBox()
        resize_grip.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK |
            Gdk.EventMask.BUTTON_RELEASE_MASK |
            Gdk.EventMask.POINTER_MOTION_MASK
        )
        resize_grip.connect("button-press-event", self._on_resize_press)
        resize_grip.connect("motion-notify-event", self._on_resize_motion)
        resize_grip.connect("button-release-event", self._on_resize_release)
        grip_label = Gtk.Label(label="  \u25e2  ")
        grip_label.get_style_context().add_class("stats-label")
        grip_label.set_tooltip_text("Arrastra para redimensionar")
        resize_grip.add(grip_label)
        cursor = Gdk.Cursor.new_from_name(self.get_display(), "se-resize")
        resize_grip.connect("realize", lambda w: w.get_window().set_cursor(cursor))
        bottom_box.pack_end(resize_grip, False, False, 0)
        main_box.pack_start(bottom_box, False, False, 2)

        # Notes panel (hidden by default)
        self._notes_panel = NotesPanel(
            self._notes, self._theme,
            on_notes_changed=self._on_notes_changed,
        )
        self._notes_panel.set_no_show_all(True)
        self._notes_panel.hide()
        main_box.pack_start(self._notes_panel, True, True, 0)

        self._refresh()

    # --- Refresh all views ---

    def _refresh(self):
        self._task_list.rebuild(
            self._current_folder, self._filter_priority,
            search_query=self._search_query,
        )
        self._rebuild_folders()
        self._update_stats()

    def _rebuild_folders(self):
        from .components.task_list import is_today_task
        folders = self._tasks.get_folders(self._config.get("folders", []))
        counts = {}
        today_count = 0
        for task in self._tasks.tasks:
            if not task.done:
                counts[task.folder] = counts.get(task.folder, 0) + 1
                if is_today_task(task):
                    today_count += 1
        counts[TODAY_FOLDER] = today_count
        self._folder_bar.rebuild(folders, self._current_folder, counts)

    def _update_stats(self):
        from .components.task_list import is_today_task
        if self._current_folder == TODAY_FOLDER:
            folder_tasks = [t for t in self._tasks.tasks if is_today_task(t)]
        else:
            folder_tasks = [t for t in self._tasks.tasks if t.folder == self._current_folder]

        # Apply search filter to stats if search is active
        if self._search_query:
            q = self._search_query.lower()
            folder_tasks = [t for t in folder_tasks if q in t.text.lower()]

        total = len(folder_tasks)
        done = sum(1 for t in folder_tasks if t.done)
        today_done = sum(
            1 for t in folder_tasks
            if t.completed_at and t.completed_at[:10] == date.today().isoformat()
        )
        overdue = sum(
            1 for t in folder_tasks
            if not t.done and t.due and t.due < date.today().isoformat()
        )
        theme = self._theme.current
        pending = total - done
        parts = [f"{done} hechas · {pending} pendientes"]
        if today_done:
            parts.append(f"{today_done} completadas hoy")
        if overdue:
            parts.append(f"<span foreground='{theme['due_overdue']}'>{overdue} vencidas</span>")
        self._stats_label.set_markup("  ·  ".join(parts))
        self._progress_bar.set_fraction(done / total if total > 0 else 0)
        self._remove_btn.set_sensitive(done > 0)
        self._remove_btn.set_opacity(0.7 if done > 0 else 0.3)

    # --- Notes ---

    def _on_notes_toggle(self, btn):
        self._notes_visible = btn.get_active()
        if self._notes_visible:
            self._notes_panel.show()
            self._task_list.hide()
            self._task_entry.hide()
            self._folder_bar.hide()
            self._filter_bar.hide()
            self._search_entry.hide()
            self._stats_label.hide()
            self._progress_bar.hide()
            self._remove_btn.hide()
        else:
            self._notes_panel.hide()
            self._task_list.show()
            self._task_entry.show()
            self._folder_bar.show()
            self._filter_bar.show()
            self._search_entry.show()
            self._stats_label.show()
            self._progress_bar.show()
            self._remove_btn.show()

    def _on_notes_changed(self):
        # Could update stats or do other things when notes change
        pass

    def _on_key_press(self, widget, event):
        ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(event.state & Gdk.ModifierType.MOD1_MASK)
        shift = bool(event.state & Gdk.ModifierType.SHIFT_MASK)

        # Ctrl+Shift+N — toggle notes panel
        if ctrl and shift and event.keyval == Gdk.KEY_N:
            header_box = self._header.get_child()
            for child in header_box.get_children():
                if isinstance(child, Gtk.ToggleButton):
                    child.set_active(not child.get_active())
                    return True

        # Ctrl+F — focus search entry
        if ctrl and event.keyval == Gdk.KEY_f:
            self._search_entry.grab_focus()
            return True

        # Ctrl+T — activate Today view
        if ctrl and event.keyval == Gdk.KEY_t:
            self._on_folder_select(TODAY_FOLDER)
            return True

        # Alt+N — focus task entry
        if alt and event.keyval == Gdk.KEY_n:
            self._task_entry.focus()
            return True

        # Space and Delete only when focus is NOT in a text entry
        focused = self.get_focus()
        if isinstance(focused, Gtk.Entry):
            return False

        # Space — toggle done on selected task
        if event.keyval == Gdk.KEY_space:
            idx = self._task_list.get_selected_index()
            if idx is not None:
                tasks = self._tasks.tasks
                if idx < len(tasks):
                    task = tasks[idx]
                    task.done = not task.done
                    task.completed_at = (
                        __import__("datetime").datetime.now().isoformat()
                        if task.done else None
                    )
                    self._tasks.save()
                    self._refresh()
                    return True

        # Delete — remove selected task
        if event.keyval == Gdk.KEY_Delete:
            idx = self._task_list.get_selected_index()
            if idx is not None:
                self._delete_task(idx)
                return True

        return False

    # --- Theme ---

    def _show_theme_menu(self, btn):
        menu = Gtk.Menu()
        current = self._config.get("theme", "dracula")
        for tid, tdata in THEMES.items():
            prefix = "> " if tid == current else "   "
            item = Gtk.MenuItem(label=f"{prefix}{tdata['name']}")
            item.connect("activate", lambda _, t=tid: self._change_theme(t))
            menu.append(item)
        menu.show_all()
        menu.popup_at_widget(btn, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def _change_theme(self, theme_id):
        self._theme.change(theme_id)
        self.queue_draw()
        self._refresh()

    # --- Notifications ---

    def _show_notification_settings(self, btn):
        NotificationSettingsDialog(
            self, self._config,
            on_save=self._notif_scheduler.reconfigure,
        )

    def _show_task_reminder(self, index):
        tasks = self._tasks.tasks
        if index < len(tasks):
            TaskReminderDialog(self, tasks[index], on_save=self._tasks.save)

    # --- Task actions ---

    def _on_add_task(self, text, priority, due_text):
        task = Task(
            text=text,
            priority=priority,
            due=parse_due(due_text),
            folder=self._current_folder,
        )
        self._tasks.add(task)
        self._refresh()

    def _on_task_toggle(self, index, is_done):
        tasks = self._tasks.tasks
        if index < len(tasks):
            tasks[index].done = is_done
            tasks[index].completed_at = (
                __import__("datetime").datetime.now().isoformat() if is_done else None
            )
            self._tasks.save()
            self._update_stats()
            self._rebuild_folders()

    def _on_remove_completed(self):
        self._tasks.remove_completed(self._current_folder)
        self._refresh()

    def _show_task_menu(self, event, index):
        tasks = self._tasks.tasks
        if index >= len(tasks):
            return
        menu = Gtk.Menu()

        edit_item = Gtk.MenuItem(label="\u270f Editar")
        edit_item.connect("activate", lambda _: self._task_list._start_edit(index))
        menu.append(edit_item)
        menu.append(Gtk.SeparatorMenuItem())

        # Priority submenu
        prio_item = Gtk.MenuItem(label="Prioridad")
        prio_menu = Gtk.Menu()
        for pid, pinfo in [("high", "Alta"), ("medium", "Media"), ("low", "Baja"), ("none", "Sin prioridad")]:
            item = Gtk.MenuItem(label=f"{PRIORITIES[pid]['label']} {pinfo}")
            item.connect("activate", lambda _, p=pid: self._set_task_priority(index, p))
            prio_menu.append(item)
        prio_item.set_submenu(prio_menu)
        menu.append(prio_item)

        # Move to folder
        folders = self._tasks.get_folders(self._config.get("folders", []))
        if len(folders) > 1:
            move_item = Gtk.MenuItem(label="\U0001f4c1 Mover a carpeta")
            move_menu = Gtk.Menu()
            cur = tasks[index].folder
            for fname in folders:
                if fname != cur:
                    fitem = Gtk.MenuItem(label=fname)
                    fitem.connect("activate", lambda _, f=fname: self._move_task_to_folder(index, f))
                    move_menu.append(fitem)
            move_item.set_submenu(move_menu)
            menu.append(move_item)

        # Due date shortcuts
        for label, due_val in [
            ("Fecha: hoy", date.today().isoformat()),
            ("Fecha: mañana", (date.today() + timedelta(days=1)).isoformat()),
            ("Quitar fecha", None),
        ]:
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda _, d=due_val: self._set_task_due(index, d))
            menu.append(item)

        # Reminder
        reminder_item = Gtk.MenuItem(label="\U0001f514 Recordatorio")
        reminder_item.connect("activate", lambda _: self._show_task_reminder(index))
        menu.append(reminder_item)

        # Notes
        notes_item = Gtk.MenuItem(label="\U0001f4cb Notas...")
        notes_item.connect("activate", lambda _: self._edit_task_notes(index))
        menu.append(notes_item)

        menu.append(Gtk.SeparatorMenuItem())
        del_item = Gtk.MenuItem(label="\U0001f5d1 Eliminar")
        del_item.connect("activate", lambda _: self._delete_task(index))
        menu.append(del_item)

        menu.show_all()
        menu.popup_at_pointer(event)

    def _set_task_priority(self, index, priority):
        tasks = self._tasks.tasks
        if index < len(tasks):
            tasks[index].priority = priority
            self._tasks.save()
            self._refresh()

    def _move_task_to_folder(self, index, folder):
        tasks = self._tasks.tasks
        if index < len(tasks):
            tasks[index].folder = folder
            self._tasks.save()
            self._refresh()

    def _set_task_due(self, index, due_value):
        tasks = self._tasks.tasks
        if index < len(tasks):
            tasks[index].due = due_value
            self._tasks.save()
            self._refresh()

    def _edit_task_notes(self, index):
        tasks = self._tasks.tasks
        if index >= len(tasks):
            return
        task = tasks[index]
        dialog = Gtk.Dialog(
            title=f"Notas: {task.text[:30]}{'...' if len(task.text) > 30 else ''}",
            transient_for=self,
            flags=0,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_SAVE, Gtk.ResponseType.OK,
        )
        dialog.set_default_size(400, 300)
        textview = Gtk.TextView()
        textview.set_wrap_mode(Gtk.WrapMode.WORD)
        buf = textview.get_buffer()
        buf.set_text(task.notes or "", -1)
        box = dialog.get_content_area()
        box.add(Gtk.Label(label="Notas adicionales (opcional):"))
        box.add(textview)
        box.show_all()
        if dialog.run() == Gtk.ResponseType.OK:
            start, end = buf.get_bounds()
            task.notes = buf.get_text(start, end, False).strip()
            self._tasks.save()
        dialog.destroy()

    def _delete_task(self, index):
        self._tasks.remove(index)
        self._refresh()

    # --- Folder actions ---

    def _on_folder_select(self, folder_name):
        if folder_name is not None:
            self._current_folder = folder_name
            self._config.set("current_folder", folder_name)
        self._refresh()

    def _on_folder_add(self, name):
        self._current_folder = name
        folders = self._config.get("folders", [])
        if name not in folders:
            folders.append(name)
        self._config.update({"folders": folders, "current_folder": name})
        self._refresh()

    def _on_folder_rename(self, old_name, new_name):
        # TODAY_FOLDER is virtual — cannot be renamed
        if old_name == TODAY_FOLDER:
            return
        for t in self._tasks.tasks:
            if t.folder == old_name:
                t.folder = new_name
        self._tasks.save()
        if self._current_folder == old_name:
            self._current_folder = new_name
        folders = self._config.get("folders", [])
        if old_name in folders:
            folders[folders.index(old_name)] = new_name
        elif new_name not in folders:
            folders.append(new_name)
        self._config.update({"folders": folders, "current_folder": self._current_folder})
        self._refresh()

    def _on_folder_delete(self, folder_name):
        # TODAY_FOLDER is virtual — cannot be deleted
        if folder_name == TODAY_FOLDER:
            return
        for t in self._tasks.tasks:
            if t.folder == folder_name:
                t.folder = DEFAULT_FOLDER
        self._tasks.save()
        if self._current_folder == folder_name:
            self._current_folder = DEFAULT_FOLDER
        folders = self._config.get("folders", [])
        if folder_name in folders:
            folders.remove(folder_name)
        self._config.update({"folders": folders, "current_folder": self._current_folder})
        self._refresh()

    # --- Search ---

    def _on_search_changed(self, entry):
        self._search_query = entry.get_text()
        self._refresh()

    # --- Filter ---

    def _on_filter_change(self, filter_id):
        self._filter_priority = filter_id
        self._task_list.rebuild(
            self._current_folder, self._filter_priority,
            search_query=self._search_query,
        )
        self._update_stats()

    # --- Pomodoro ---

    def _on_pomo_start(self, btn):
        if not self._pomodoro.running:
            self._pomodoro.start_work()
            self._pomo_bar.update_display()
            notify("Pomodoro", "Tiempo de enfocarse (25 min)")

    def _on_pomo_stop(self, btn):
        self._pomodoro.reset()
        self._pomo_bar.reset_display()

    def _on_pomo_tick(self):
        self._pomo_bar.update_display()

    def _on_pomo_finish(self):
        if self._pomodoro.is_work:
            notify("Pomodoro", "Buen trabajo! Tiempo de descanso.")
            self._pomodoro.start_break()
        else:
            notify("Pomodoro", "Descanso terminado. A trabajar!")
            self._pomodoro.start_work()
        self._pomo_bar.update_display()

    # --- Public interface for TrayIndicator ---

    def focus_entry(self):
        self._task_entry.focus()

    def start_pomodoro(self):
        self._on_pomo_start(None)
