"""Main window — orchestrates components, delegates to stores."""

from datetime import date, timedelta

import cairo
from gi.repository import Gtk, Gdk, GLib

from .constants import (
    DEFAULT_WIDTH, DEFAULT_HEIGHT, MIN_WIDTH, MIN_HEIGHT,
    DEFAULT_FOLDER, TODAY_FOLDER, PRIORITIES, NOTES_FILE, FILE_INDEX_DB,
    NOTES_WIDTH, NOTES_HEIGHT, NOTES_MIN_WIDTH, NOTES_MIN_HEIGHT,
    NOTES_SPLIT_MONITOR_MIN, NOTES_SPLIT_WIDTH, NOTES_SPLIT_HEIGHT,
    NOTES_SPLIT_TASKS_WIDTH, NOTES_SPLIT_MIN_WIDTH, NOTES_SPLIT_MIN_HEIGHT,
    SEARCH_DEBOUNCE_MS, TASK_SAVE_DEBOUNCE_MS,
    FILE_SEARCH_PANEL_WIDTH, FILE_SEARCH_PANEL_HEIGHT,
    FILE_SEARCH_PANEL_MIN_WIDTH, FILE_SEARCH_PANEL_MIN_HEIGHT,
    CLIPBOARD_PANEL_WIDTH, CLIPBOARD_PANEL_HEIGHT,
    CLIPBOARD_PANEL_MIN_WIDTH, CLIPBOARD_PANEL_MIN_HEIGHT,
    CLIPBOARD_PREVIEW_WIDTH, CLIPBOARD_PREVIEW_HEIGHT,
)
from .search_window import FileSearchPanel
from .clipboard_history import ClipboardHistoryPanel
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
    def __init__(
        self, config, task_store, theme_manager,
        on_minimize=None, on_file_search=None, on_screenshot=None, on_clipboard=None,
        search_controller=None, clipboard_controller=None,
        screenshot_editor_visible=None,
    ):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._config = config
        self._tasks = task_store
        self._theme = theme_manager
        self._on_minimize = on_minimize
        self._on_file_search = on_file_search
        self._on_screenshot = on_screenshot
        self._on_clipboard = on_clipboard
        self._search_controller = search_controller
        self._clipboard_controller = clipboard_controller
        self._screenshot_editor_visible = screenshot_editor_visible
        self._file_search_hotkey_ok = False
        self._screenshot_hotkey_ok = False
        self._clipboard_hotkey_ok = False
        self._filter_priority = "all"
        self._current_folder = config.get("current_folder", DEFAULT_FOLDER)
        self._notes_visible = False
        self._notes_split = False
        self._pre_notes_geometry = None
        self._search_visible = False
        self._clipboard_visible = False
        self._pre_panel_geometry = None
        self._file_search_panel = None
        self._clipboard_panel = None
        self._search_query = ""
        self._search_timeout_id = None
        self._task_save_timeout_id = None
        self._recover_timeout_id = None

        self._setup_window()
        self._theme.apply()

        self._pomodoro = PomodoroTimer(
            on_tick=self._on_pomo_tick,
            on_finish=self._on_pomo_finish,
        )

        self._visual_fx = VisualEffectController()
        self._visual_fx.set_pulse_task_callback(self._pulse_task_widget)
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
        self.connect("delete-event", self._on_delete_event)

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
        # Notes/search/clipboard geometry is temporary — persist the compact size.
        saved = None
        if self._notes_visible and self._pre_notes_geometry:
            saved = self._pre_notes_geometry
        elif (self._search_visible or self._clipboard_visible) and self._pre_panel_geometry:
            saved = self._pre_panel_geometry
        if saved:
            w = saved["width"]
            h = saved["height"]
            if saved.get("x") is not None:
                x = saved["x"]
                y = saved["y"]
        else:
            w, h = self.get_size()
        self._config.update({"x": x, "y": y, "width": w, "height": h})

    def _cancel_recover_timeout(self):
        if self._recover_timeout_id is not None:
            GLib.source_remove(self._recover_timeout_id)
            self._recover_timeout_id = None

    def _on_map(self, widget, event):
        self._cancel_recover_timeout()
        self._recover_timeout_id = GLib.timeout_add(500, self._recover_window)
        return False

    def _recover_window(self):
        self._recover_timeout_id = None
        if self.get_window():
            if self._screenshot_editor_open():
                self.set_keep_above(False)
                return False
            self.set_keep_above(True)
            if not self._aux_panel_open():
                self._position_window()
                self.resize(
                    self._config.get("width", DEFAULT_WIDTH),
                    self._config.get("height", DEFAULT_HEIGHT),
                )
        return False

    def _on_delete_event(self, widget, event):
        self._on_close()
        return True

    # --- Resize ---

    def _on_resize_press(self, widget, event):
        if event.button == 1:
            self._cancel_recover_timeout()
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
            self, lambda b: self._on_close(), self._show_theme_menu,
            on_notifications_click=self._show_notification_settings,
            on_minimize=lambda b: self._on_minimize_clicked(),
        )
        main_box.pack_start(self._header, False, False, 0)

        # Notes toggle button
        self._notes_toggle_btn = Gtk.ToggleButton(label="\U0001f4dd")
        self._notes_toggle_btn.set_tooltip_text("Bloc de notas (Ctrl+Shift+N)")
        self._notes_toggle_btn.connect("toggled", self._on_notes_toggle)
        header_box = self._header.get_child()
        if header_box:
            title_label = header_box.get_children()[0]
            header_box.reorder_child(title_label, 0)
            header_box.pack_start(self._notes_toggle_btn, False, False, 4)

        self._file_search_btn = Gtk.Button(label="\U0001f50d")
        self._file_search_btn.get_style_context().add_class("close-btn")
        self._file_search_btn.set_relief(Gtk.ReliefStyle.NONE)
        self._file_search_btn.set_tooltip_text("Buscar archivos (Ctrl+Shift+F)")
        self._file_search_btn.connect("clicked", lambda *_: self.open_file_search())
        if header_box:
            header_box.pack_start(self._file_search_btn, False, False, 4)

        self._screenshot_btn = Gtk.Button(label="\U0001f4f7")
        self._screenshot_btn.get_style_context().add_class("close-btn")
        self._screenshot_btn.set_relief(Gtk.ReliefStyle.NONE)
        self._screenshot_btn.set_tooltip_text("Capturar pantalla (Ctrl+Shift+S)")
        self._screenshot_btn.connect("clicked", lambda *_: self.open_screenshot())
        if header_box:
            header_box.pack_start(self._screenshot_btn, False, False, 4)

        self._clipboard_btn = Gtk.Button(label="\U0001f4cb")
        self._clipboard_btn.get_style_context().add_class("close-btn")
        self._clipboard_btn.set_relief(Gtk.ReliefStyle.NONE)
        self._clipboard_btn.set_tooltip_text("Historial del portapapeles (Ctrl+Shift+H)")
        self._clipboard_btn.connect("clicked", lambda *_: self.open_clipboard())
        if header_box:
            header_box.pack_start(self._clipboard_btn, False, False, 4)

        # Content: tasks | notes (split on wide screens)
        self._content_paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self._content_paned.set_wide_handle(True)
        main_box.pack_start(self._content_paned, True, True, 0)

        self._tasks_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._content_paned.pack1(self._tasks_box, True, False)

        # Stats
        stats_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        stats_box.set_margin_bottom(4)
        self._stats_label = Gtk.Label()
        self._stats_label.get_style_context().add_class("stats-label")
        stats_box.pack_start(self._stats_label, False, False, 0)
        self._tasks_box.pack_start(stats_box, False, False, 0)

        self._progress_bar = Gtk.ProgressBar()
        self._progress_bar.get_style_context().add_class("progress-bar")
        self._tasks_box.pack_start(self._progress_bar, False, False, 2)

        # Pomodoro
        self._pomo_bar = PomodoroBar(
            self._pomodoro, self._on_pomo_start, self._on_pomo_stop,
        )
        self._tasks_box.pack_start(self._pomo_bar, False, False, 0)
        self._pomo_sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        self._tasks_box.pack_start(self._pomo_sep, False, False, 2)

        # Folders
        self._folder_bar = FolderBar(
            on_select=self._on_folder_select,
            on_add=self._on_folder_add,
            on_rename=self._on_folder_rename,
            on_delete=self._on_folder_delete,
        )
        self._tasks_box.pack_start(self._folder_bar, False, False, 0)

        # Search
        self._search_entry = Gtk.SearchEntry()
        self._search_entry.set_placeholder_text("Buscar tareas... (Ctrl+F)")
        self._search_entry.connect("search-changed", self._on_search_changed)
        self._tasks_box.pack_start(self._search_entry, False, False, 2)

        # Filters
        self._filter_bar = FilterBar(on_filter_change=self._on_filter_change)
        self._tasks_box.pack_start(self._filter_bar, False, False, 0)

        # Task list
        self._task_list = TaskListView(
            self._tasks, self._theme,
            on_toggle=self._on_task_toggle,
            on_edit=self._on_task_edited,
            on_context_menu=self._show_task_menu,
        )
        self._tasks_box.pack_start(self._task_list, True, True, 4)

        # Task entry
        self._task_entry = TaskEntryBar(on_add=self._on_add_task)
        self._tasks_box.pack_start(self._task_entry, False, False, 0)

        # Bottom (tasks)
        bottom_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self._remove_btn = Gtk.Button(label="Limpiar completadas")
        self._remove_btn.get_style_context().add_class("remove-btn")
        self._remove_btn.connect("clicked", lambda b: self._on_remove_completed())
        bottom_box.pack_start(self._remove_btn, True, True, 0)
        self._tasks_box.pack_start(bottom_box, False, False, 2)

        # Notes panel
        self._notes_panel = NotesPanel(
            self._notes,
            self._theme,
            on_notes_changed=self._on_notes_changed,
            folder_provider=self._notes_folder_list,
        )
        self._notes_panel.set_no_show_all(True)
        self._notes_panel.hide()
        self._content_paned.pack2(self._notes_panel, True, False)

        index_db = (
            self._search_controller.index_db
            if self._search_controller is not None
            else FILE_INDEX_DB
        )
        roots = (
            self._search_controller.roots
            if self._search_controller is not None
            else None
        )
        self._file_search_panel = FileSearchPanel(
            index_db,
            roots=roots,
            on_close=self.leave_file_search_mode,
            on_opened=self.leave_file_search_mode,
        )
        self._file_search_panel.set_no_show_all(True)
        self._file_search_panel.hide()
        main_box.pack_start(self._file_search_panel, True, True, 0)
        if self._search_controller is not None:
            self._search_controller.bind_panel(self._file_search_panel)

        if self._clipboard_controller is not None:
            self._clipboard_panel = ClipboardHistoryPanel(
                self._clipboard_controller.store,
                self._clipboard_controller.watcher,
                on_close=self.leave_clipboard_mode,
                on_preview_changed=self._on_clipboard_preview_changed,
            )
            self._clipboard_panel.set_no_show_all(True)
            self._clipboard_panel.hide()
            main_box.pack_start(self._clipboard_panel, True, True, 0)
            self._clipboard_controller.bind_panel(self._clipboard_panel)

        # Global resize grip (visible in tasks and notes modes)
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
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
        footer.pack_end(resize_grip, False, False, 0)
        main_box.pack_start(footer, False, False, 0)

        self._refresh()
        self._warn_if_load_errors()

    def _warn_if_load_errors(self):
        messages = []
        for store in (self._tasks, self._notes, self._config):
            err = getattr(store, "load_error", None)
            if err:
                messages.append(err)
        if not messages:
            return
        notify("TODO Widget", " ".join(messages), urgency="critical")

    def _pulse_task_widget(self, task):
        row = self._task_list.row_for_task(task)
        if row is not None:
            return row
        return self._header

    def _flush_task_save(self):
        self._task_save_timeout_id = None
        if hasattr(self._tasks, "save_background"):
            self._tasks.save_background()
        else:
            self._tasks.save()
        return False

    def _schedule_task_save(self):
        if self._task_save_timeout_id is not None:
            GLib.source_remove(self._task_save_timeout_id)
        self._task_save_timeout_id = GLib.timeout_add(
            TASK_SAVE_DEBOUNCE_MS, self._flush_task_save
        )

    def _flush_all_saves(self):
        if self._task_save_timeout_id is not None:
            GLib.source_remove(self._task_save_timeout_id)
            self._task_save_timeout_id = None
        if self._search_timeout_id is not None:
            GLib.source_remove(self._search_timeout_id)
            self._search_timeout_id = None
        self._cancel_recover_timeout()
        self._notes_panel.prepare_hide()
        if hasattr(self._tasks, "flush"):
            self._tasks.flush()
        else:
            self._tasks.save()
        if hasattr(self._notes, "flush"):
            self._notes.flush()

    def _on_minimize_clicked(self):
        self._flush_all_saves()
        if self._search_visible:
            self.leave_file_search_mode()
        if self._clipboard_visible:
            self.leave_clipboard_mode()
        if self._on_minimize:
            self._on_minimize()
        else:
            self.hide()

    def _on_close(self, *_args):
        """Cerrar: salir de la app. Minimizar oculta y muestra el FAB."""
        self._flush_all_saves()
        self.save_position()
        Gtk.main_quit()

    # --- Refresh all views ---

    def _refresh_task_list(self):
        self._task_list.rebuild(
            self._current_folder, self._filter_priority,
            search_query=self._search_query,
        )

    def _refresh_list_and_stats(self):
        if not self._task_list.try_refresh_in_place(
            self._current_folder, self._filter_priority, self._search_query
        ):
            self._refresh_task_list()
        self._update_stats()

    def _refresh(self):
        self._refresh_task_list()
        self._rebuild_folders()
        self._update_stats()

    def _on_task_edited(self):
        self._refresh_list_and_stats()
        self._update_folder_counts()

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
        if not self._folder_bar.update_counts(folders, self._current_folder, counts):
            self._folder_bar.rebuild(folders, self._current_folder, counts)

    def _update_folder_counts(self):
        self._rebuild_folders()

    def _update_stats(self):
        from .components.task_list import is_today_task
        if self._current_folder == TODAY_FOLDER:
            folder_tasks = [t for t in self._tasks.tasks if is_today_task(t)]
        else:
            folder_tasks = [t for t in self._tasks.tasks if t.folder == self._current_folder]

        # Apply search filter to stats if search is active
        if self._search_query:
            matched_ids = {
                t.id for _, t in self._tasks.search_tasks(self._search_query)
            }
            folder_tasks = [t for t in folder_tasks if t.id in matched_ids]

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

    def _aux_panel_open(self) -> bool:
        return self._notes_visible or self._search_visible or self._clipboard_visible

    def _screenshot_editor_open(self) -> bool:
        checker = getattr(self, "_screenshot_editor_visible", None)
        if callable(checker):
            try:
                return bool(checker())
            except Exception:
                return False
        return False

    def _save_panel_geometry(self):
        if self._pre_panel_geometry is None and not self._notes_visible:
            w, h = self.get_size()
            x, y = self.get_position()
            self._pre_panel_geometry = {"width": w, "height": h, "x": x, "y": y}

    def _restore_panel_geometry(self):
        self.set_size_request(MIN_WIDTH, MIN_HEIGHT)
        geo = self._pre_panel_geometry
        if geo:
            self.resize(geo["width"], geo["height"])
            if geo.get("x") is not None and geo.get("y") is not None:
                self.move(geo["x"], geo["y"])
            self._pre_panel_geometry = None
        self.save_position()

    def _fit_on_screen(self, width: int, height: int):
        try:
            display = Gdk.Display.get_default()
            monitor = display.get_primary_monitor() or display.get_monitor(0)
            geo = monitor.get_geometry()
            x, y = self.get_position()
            x = min(max(geo.x, x), geo.x + geo.width - width - 8)
            y = min(max(geo.y, y), geo.y + geo.height - height - 8)
            self.move(x, y)
        except Exception:
            pass

    def _enlarge_for_panel(self, width: int, height: int, min_w: int, min_h: int):
        self._save_panel_geometry()
        self._content_paned.hide()
        self.set_size_request(min_w, min_h)
        current_w, current_h = self.get_size()
        target_w = max(width, current_w, min_w)
        target_h = max(height, current_h, min_h)
        self.resize(target_w, target_h)
        self._fit_on_screen(target_w, target_h)

    def _leave_search_or_clipboard(self, restore=True):
        if self._search_visible:
            self.leave_file_search_mode(restore=restore)
        if self._clipboard_visible:
            self.leave_clipboard_mode(restore=restore)

    def _on_notes_toggle(self, btn):
        opening = btn.get_active()
        if opening:
            self._leave_search_or_clipboard(restore=True)
        self._notes_visible = opening
        if self._notes_visible:
            self._enter_notes_mode()
        else:
            self._leave_notes_mode()

    def _should_use_split(self) -> bool:
        """Split tareas|notas on wide monitors (or forced by config)."""
        pref = self._config.get("notes_split")
        if pref is True:
            return True
        if pref is False:
            return False
        try:
            display = Gdk.Display.get_default()
            monitor = display.get_primary_monitor() or display.get_monitor(0)
            geo = monitor.get_geometry()
            return geo.width >= NOTES_SPLIT_MONITOR_MIN
        except Exception:
            return False

    def _enter_notes_mode(self):
        w, h = self.get_size()
        x, y = self.get_position()
        self._pre_notes_geometry = {"width": w, "height": h, "x": x, "y": y}
        self._notes_split = self._should_use_split()

        self._notes_panel.show()
        self._notes_panel._refresh()

        if self._notes_split:
            self._tasks_box.show()
            self.set_size_request(NOTES_SPLIT_MIN_WIDTH, NOTES_SPLIT_MIN_HEIGHT)
            target_w = max(NOTES_SPLIT_WIDTH, w)
            target_h = max(NOTES_SPLIT_HEIGHT, h)
            self.resize(target_w, target_h)

            def _set_pos():
                self._content_paned.set_position(NOTES_SPLIT_TASKS_WIDTH)
                return False

            GLib.idle_add(_set_pos)
        else:
            self._tasks_box.hide()
            self.set_size_request(NOTES_MIN_WIDTH, NOTES_MIN_HEIGHT)
            target_w = max(NOTES_WIDTH, w)
            target_h = max(NOTES_HEIGHT, h)
            self.resize(target_w, target_h)

        GLib.idle_add(self._notes_panel.focus_search)

    def _leave_notes_mode(self):
        self._notes_panel.prepare_hide()
        self._notes_panel.hide()
        self._tasks_box.show()
        self._notes_split = False

        self.set_size_request(MIN_WIDTH, MIN_HEIGHT)
        geo = self._pre_notes_geometry
        if geo:
            self.resize(geo["width"], geo["height"])
            if geo.get("x") is not None and geo.get("y") is not None:
                self.move(geo["x"], geo["y"])
            self._pre_notes_geometry = None
        self.save_position()

    def _on_notes_changed(self):
        pass

    def _on_key_press(self, widget, event):
        ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(event.state & Gdk.ModifierType.MOD1_MASK)
        shift = bool(event.state & Gdk.ModifierType.SHIFT_MASK)

        # Esc — leave file search or clipboard and restore the compact widget
        if event.keyval == Gdk.KEY_Escape:
            if self._search_visible:
                self.leave_file_search_mode()
                return True
            if self._clipboard_visible:
                self.leave_clipboard_mode()
                return True

        # Ctrl+Shift+N — toggle notes panel
        if ctrl and shift and event.keyval == Gdk.KEY_N:
            self._notes_toggle_btn.set_active(not self._notes_toggle_btn.get_active())
            return True

        # Ctrl+Shift+F — file search panel (separate from task search)
        if ctrl and shift and event.keyval == Gdk.KEY_F:
            self.open_file_search()
            return True

        # Ctrl+Shift+S — screenshot editor (widget must be focused)
        if ctrl and shift and event.keyval == Gdk.KEY_S:
            self.open_screenshot()
            return True

        # Ctrl+Shift+H — clipboard history (widget must be focused)
        if ctrl and shift and event.keyval == Gdk.KEY_H:
            self.open_clipboard()
            return True

        # Ctrl+F — focus the relevant search
        if ctrl and event.keyval == Gdk.KEY_f:
            if self._search_visible and self._file_search_panel is not None:
                self._file_search_panel.focus_search()
            elif self._clipboard_visible and self._clipboard_panel is not None:
                self._clipboard_panel.focus_search()
            elif self._notes_visible and (
                not self._notes_split or self._focus_in_notes()
            ):
                self._notes_panel.focus_search()
            else:
                self._search_entry.grab_focus()
            return True

        # Notes-mode shortcuts
        if self._notes_visible:
            if ctrl and event.keyval == Gdk.KEY_n:
                self._notes_panel.new_note()
                return True
            focused = self.get_focus()
            in_text = isinstance(focused, (Gtk.Entry, Gtk.TextView, Gtk.SearchEntry))
            if self._focus_in_notes() and not in_text:
                if event.keyval in (Gdk.KEY_Up, Gdk.KEY_KP_Up):
                    self._notes_panel.select_adjacent(-1)
                    return True
                if event.keyval in (Gdk.KEY_Down, Gdk.KEY_KP_Down):
                    self._notes_panel.select_adjacent(1)
                    return True
                if event.keyval == Gdk.KEY_Delete:
                    self._notes_panel._on_delete_note(None)
                    return True
            if not self._notes_split:
                return False
            # Split: allow task shortcuts when focus is on the tasks column

        # Ctrl+T — activate Today view (tasks mode / split)
        if ctrl and event.keyval == Gdk.KEY_t and (
            not self._notes_visible or self._notes_split
        ):
            self._on_folder_select(TODAY_FOLDER)
            return True

        # Alt+N — focus task entry
        if alt and event.keyval == Gdk.KEY_n and (
            not self._notes_visible or self._notes_split
        ):
            self._task_entry.focus()
            return True

        # Space / Delete only outside text widgets
        focused = self.get_focus()
        if isinstance(focused, (Gtk.Entry, Gtk.TextView, Gtk.SearchEntry)):
            return False
        if self._notes_visible and not self._notes_split:
            return False
        if self._notes_visible and self._notes_split and self._focus_in_notes():
            return False
        if self._search_visible or self._clipboard_visible:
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
                    self._schedule_task_save()
                    self._after_task_mutation()
                    return True

        # Delete — remove selected task
        if event.keyval == Gdk.KEY_Delete:
            idx = self._task_list.get_selected_index()
            if idx is not None:
                self._delete_task(idx)
                return True

        return False

    def _focus_in_notes(self) -> bool:
        focused = self.get_focus()
        if focused is None:
            return False
        w = focused
        while w is not None:
            if w is self._notes_panel:
                return True
            w = w.get_parent()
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
        folder = self._current_folder
        due = parse_due(due_text)
        # "Hoy" is a virtual filter — persist into General (or due=today)
        if folder == TODAY_FOLDER:
            folder = DEFAULT_FOLDER
            if due is None:
                due = date.today().isoformat()
        task = Task(
            text=text,
            priority=priority,
            due=due,
            folder=folder,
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
            self._schedule_task_save()
            self._after_task_mutation()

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

        # Detalle corto (Task.notes) vs Bloc (NoteStore)
        detail_item = Gtk.MenuItem(label="\U0001f4dd Detalle de la tarea...")
        detail_item.connect("activate", lambda _: self._edit_task_detail(index))
        menu.append(detail_item)

        bloc_item = Gtk.MenuItem(label="\U0001f4c4 Abrir en el bloc")
        bloc_item.connect("activate", lambda _: self._open_task_in_bloc(index))
        menu.append(bloc_item)

        menu.append(Gtk.SeparatorMenuItem())
        del_item = Gtk.MenuItem(label="\U0001f5d1 Eliminar")
        del_item.connect("activate", lambda _: self._delete_task(index))
        menu.append(del_item)

        menu.show_all()
        menu.popup_at_pointer(event)

    def _after_task_mutation(self):
        self._refresh_list_and_stats()
        self._update_folder_counts()

    def _set_task_priority(self, index, priority):
        tasks = self._tasks.tasks
        if index < len(tasks):
            tasks[index].priority = priority
            self._schedule_task_save()
            self._after_task_mutation()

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
            self._schedule_task_save()
            self._after_task_mutation()

    def _edit_task_detail(self, index):
        """Edita el detalle corto de la tarea (Task.notes) — no es el bloc."""
        tasks = self._tasks.tasks
        if index >= len(tasks):
            return
        task = tasks[index]
        dialog = Gtk.Dialog(
            title=f"Detalle: {task.text[:30]}{'...' if len(task.text) > 30 else ''}",
            transient_for=self,
            flags=0,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_SAVE, Gtk.ResponseType.OK,
        )
        dialog.set_default_size(400, 280)
        textview = Gtk.TextView()
        textview.set_wrap_mode(Gtk.WrapMode.WORD)
        buf = textview.get_buffer()
        buf.set_text(task.notes or "", -1)
        box = dialog.get_content_area()
        box.set_spacing(6)
        box.add(Gtk.Label(
            label="Detalle corto de esta tarea.\n"
                  "Para notas largas usa «Abrir en el bloc».",
            xalign=0,
        ))
        box.add(textview)
        box.show_all()
        if dialog.run() == Gtk.ResponseType.OK:
            start, end = buf.get_bounds()
            task.notes = buf.get_text(start, end, False).strip()
            self._schedule_task_save()
            self._after_task_mutation()
        dialog.destroy()

    def _open_task_in_bloc(self, index):
        """Abre o crea una nota del bloc ligada a la tarea."""
        tasks = self._tasks.tasks
        if index >= len(tasks):
            return
        task = tasks[index]
        note_idx = self._notes.get_or_create_for_task(task)
        if not self._notes_visible:
            self._notes_toggle_btn.set_active(True)
        else:
            self._notes_panel._refresh()
        self._notes_panel.open_note_index(note_idx)

    def _notes_folder_list(self):
        """Carpetas compartidas: tareas + config + las del propio bloc."""
        return self._notes.get_folders(
            self._tasks.get_folders(self._config.get("folders", []))
        )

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
        if self._search_timeout_id is not None:
            GLib.source_remove(self._search_timeout_id)
        self._search_timeout_id = GLib.timeout_add(
            SEARCH_DEBOUNCE_MS, self._apply_search
        )

    def _apply_search(self):
        self._search_timeout_id = None
        # Search only rebuilds the task list; folders and stats stay put
        # except stats labels, which are cheap and reflect the visible filter.
        self._refresh_task_list()
        self._update_stats()
        return False

    # --- Filter ---

    def _on_filter_change(self, filter_id):
        self._filter_priority = filter_id
        self._refresh_task_list()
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

    def set_file_search_hotkey_ok(self, ok: bool):
        self._file_search_hotkey_ok = bool(ok)
        if ok:
            tip = "Buscar archivos (Ctrl+Alt+Espacio o Ctrl+Shift+F)"
        else:
            tip = "Buscar archivos (Ctrl+Shift+F)"
        self._file_search_btn.set_tooltip_text(tip)

    def open_file_search(self):
        if self._on_file_search:
            self._on_file_search()
        else:
            self.enter_file_search_mode()

    def enter_file_search_mode(self):
        if self._file_search_panel is None:
            return
        if self._notes_visible:
            self._notes_toggle_btn.set_active(False)
        if self._clipboard_visible:
            self.leave_clipboard_mode(restore=False)
        if self._search_visible:
            self._file_search_panel.present_search()
            self.present()
            return
        self._search_visible = True
        self._enlarge_for_panel(
            FILE_SEARCH_PANEL_WIDTH, FILE_SEARCH_PANEL_HEIGHT,
            FILE_SEARCH_PANEL_MIN_WIDTH, FILE_SEARCH_PANEL_MIN_HEIGHT,
        )
        self._file_search_panel.set_no_show_all(False)
        self._file_search_panel.present_search()
        self._file_search_panel.set_no_show_all(True)
        self.present()
        self._file_search_panel.focus_search()

    def leave_file_search_mode(self, restore=True):
        if not self._search_visible:
            return
        self._search_visible = False
        if self._file_search_panel is not None:
            self._file_search_panel.hide()
        self._content_paned.show()
        self._tasks_box.show()
        if restore:
            self._restore_panel_geometry()

    def set_screenshot_hotkey_ok(self, ok: bool):
        self._screenshot_hotkey_ok = bool(ok)
        if ok:
            tip = "Capturar pantalla (Ctrl+Alt+S o Ctrl+Shift+S)"
        else:
            tip = "Capturar pantalla (Ctrl+Shift+S)"
        self._screenshot_btn.set_tooltip_text(tip)

    def open_screenshot(self):
        if self._on_screenshot:
            self._on_screenshot()

    def set_clipboard_hotkey_ok(self, ok: bool):
        self._clipboard_hotkey_ok = bool(ok)
        if ok:
            tip = "Historial del portapapeles (Ctrl+Alt+V o Ctrl+Shift+H)"
        else:
            tip = "Historial del portapapeles (Ctrl+Shift+H)"
        self._clipboard_btn.set_tooltip_text(tip)

    def open_clipboard(self):
        if self._on_clipboard:
            self._on_clipboard()
        else:
            self.enter_clipboard_mode()

    def enter_clipboard_mode(self):
        if self._clipboard_panel is None:
            return
        if self._notes_visible:
            self._notes_toggle_btn.set_active(False)
        if self._search_visible:
            self.leave_file_search_mode(restore=False)
        if self._clipboard_visible:
            self._clipboard_panel.present_history()
            self.present()
            return
        self._clipboard_visible = True
        self._enlarge_for_panel(
            CLIPBOARD_PANEL_WIDTH, CLIPBOARD_PANEL_HEIGHT,
            CLIPBOARD_PANEL_MIN_WIDTH, CLIPBOARD_PANEL_MIN_HEIGHT,
        )
        self._clipboard_panel.set_no_show_all(False)
        self._clipboard_panel.present_history()
        self._clipboard_panel.set_no_show_all(True)
        self.present()
        self._clipboard_panel.focus_search()

    def leave_clipboard_mode(self, restore=True):
        if not self._clipboard_visible:
            return
        self._clipboard_visible = False
        if self._clipboard_panel is not None:
            self._clipboard_panel.hide_preview()
            self._clipboard_panel.hide()
        self._content_paned.show()
        self._tasks_box.show()
        if restore:
            self._restore_panel_geometry()

    def _on_clipboard_preview_changed(self, previewing: bool):
        if not self._clipboard_visible:
            return
        if previewing:
            current_w, current_h = self.get_size()
            target_w = max(CLIPBOARD_PREVIEW_WIDTH, current_w)
            target_h = max(CLIPBOARD_PREVIEW_HEIGHT, current_h)
            self.resize(target_w, target_h)
            self._fit_on_screen(target_w, target_h)
        else:
            current_w, current_h = self.get_size()
            target_w = max(CLIPBOARD_PANEL_WIDTH, CLIPBOARD_PANEL_MIN_WIDTH)
            target_h = max(CLIPBOARD_PANEL_HEIGHT, CLIPBOARD_PANEL_MIN_HEIGHT)
            if current_w > target_w or current_h > target_h:
                self.resize(target_w, target_h)
                self._fit_on_screen(target_w, target_h)
