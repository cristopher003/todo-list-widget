"""File-search panel hosted inside the TODO widget."""

from __future__ import annotations

import os
import threading
from typing import Callable, List, Optional

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Gio, Pango

from .constants import (
    FILE_SEARCH_DEBOUNCE_MS,
    FILE_SEARCH_LIMIT,
)
from .file_index import Result, index_count, index_exists, rebuild_index, search_index


def open_with_default_app(path: str) -> Optional[str]:
    """Open a file or folder with the desktop default app. Return error text."""
    if not path or not os.path.exists(path):
        return "Esa ruta ya no existe."
    uri = Gio.File.new_for_path(path).get_uri()
    try:
        launched = Gio.AppInfo.launch_default_for_uri(uri, None)
    except GLib.Error as exc:
        return str(exc)
    if not launched:
        return "No hay una aplicación predeterminada para abrir esa ruta."
    return None


class FileSearchPanel(Gtk.Box):
    """Search field and results, packed into the enlarged widget."""

    def __init__(self, index_db: str, roots=None, on_close=None, on_opened=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_margin_start(4)
        self.set_margin_end(4)
        self.set_margin_top(4)
        self.set_margin_bottom(4)
        self._index_db = index_db
        self._roots = roots
        self._on_close = on_close
        self._on_opened = on_opened
        self._debounce_id = None
        self._query_generation = 0
        self._rebuild_thread = None
        self._results: List[Result] = []
        self._index_ready = index_exists(index_db)
        self._indexed_count = index_count(index_db) if self._index_ready else 0

        self.connect("key-press-event", self._on_key_press)
        self.set_can_focus(True)
        self._build_ui()
        self._update_status()

    def _build_ui(self):
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        title = Gtk.Label(label="Buscar archivos", xalign=0)
        title.get_style_context().add_class("header-label")
        header.pack_start(title, True, True, 0)
        back_btn = Gtk.Button(label="Volver")
        back_btn.set_tooltip_text("Volver a las tareas (Esc)")
        back_btn.connect("clicked", lambda *_: self.request_close())
        header.pack_end(back_btn, False, False, 0)
        self.pack_start(header, False, False, 0)

        self._entry = Gtk.SearchEntry()
        self._entry.set_placeholder_text("Buscar por nombre o ruta…")
        self._entry.connect("search-changed", self._on_search_changed)
        self._entry.connect("activate", lambda *_: self.open_selected())
        self._entry.connect("key-press-event", self._on_key_press)
        self.pack_start(self._entry, False, False, 0)

        self._status = Gtk.Label(xalign=0)
        self._status.get_style_context().add_class("stats-label")
        self.pack_start(self._status, False, False, 0)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self._list = Gtk.ListBox()
        self._list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._list.connect("row-activated", lambda *_: self.open_selected())
        self._list.connect("row-selected", self._on_row_selected)
        scrolled.add(self._list)
        self.pack_start(scrolled, True, True, 0)

        self._path_label = Gtk.Label(xalign=0)
        self._path_label.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self._path_label.set_selectable(True)
        self._path_label.get_style_context().add_class("stats-label")
        self.pack_start(self._path_label, False, False, 0)

        hint = Gtk.Label(
            label="Enter abre con la aplicación predeterminada  ·  Esc vuelve a las tareas",
            xalign=0,
        )
        hint.get_style_context().add_class("stats-label")
        self.pack_start(hint, False, False, 0)

    def present_search(self):
        # no_show_all keeps the panel hidden at widget startup; lift it to show.
        self.set_no_show_all(False)
        self.show_all()
        self.set_no_show_all(True)
        self._entry.grab_focus()
        if not self._index_ready:
            self.start_rebuild()
        query = self._entry.get_text().strip()
        if query:
            self._schedule_query()

    def focus_search(self):
        self._entry.grab_focus()

    def request_close(self):
        if self._on_close:
            self._on_close()

    def start_rebuild(self):
        if self._rebuild_thread is not None and self._rebuild_thread.is_alive():
            return
        self._status.set_text("Indexando archivos…")
        thread = threading.Thread(
            target=self._rebuild_worker, name="file-index", daemon=True
        )
        self._rebuild_thread = thread
        thread.start()

    def _rebuild_worker(self):
        def progress(count):
            GLib.idle_add(self._on_index_progress, count)

        try:
            count = rebuild_index(
                self._index_db, roots=self._roots, progress_cb=progress
            )
            GLib.idle_add(self._on_index_ready, count, None)
        except Exception as exc:
            GLib.idle_add(self._on_index_ready, 0, str(exc))

    def _on_index_progress(self, count):
        if not self._index_ready:
            self._status.set_text(f"Indexando archivos… {count}")
        return False

    def _on_index_ready(self, count, error):
        if error:
            self._status.set_text(f"No se pudo indexar: {error}")
            return False
        self._index_ready = True
        self._indexed_count = count
        self._update_status()
        if self._entry.get_text().strip():
            self._schedule_query()
        return False

    def _on_search_changed(self, _entry):
        self._schedule_query()

    def _schedule_query(self):
        if self._debounce_id is not None:
            GLib.source_remove(self._debounce_id)
        self._debounce_id = GLib.timeout_add(
            FILE_SEARCH_DEBOUNCE_MS, self._start_query
        )

    def _start_query(self):
        self._debounce_id = None
        query = self._entry.get_text().strip()
        self._query_generation += 1
        generation = self._query_generation
        if not query:
            self._show_results([])
            self._update_status()
            return False
        if not self._index_ready and not index_exists(self._index_db):
            self._status.set_text("Indexando archivos…")
            return False
        self._status.set_text("Buscando…")
        thread = threading.Thread(
            target=self._query_worker,
            args=(query, generation),
            name="file-query",
            daemon=True,
        )
        thread.start()
        return False

    def _query_worker(self, query, generation):
        try:
            results = search_index(self._index_db, query, limit=FILE_SEARCH_LIMIT)
            error = None
        except Exception as exc:
            results = []
            error = str(exc)
        GLib.idle_add(self._on_query_done, generation, query, results, error)

    def _on_query_done(self, generation, query, results, error):
        if generation != self._query_generation:
            return False
        if query != self._entry.get_text().strip():
            return False
        if error:
            self._status.set_text(f"Error al buscar: {error}")
            return False
        self._show_results(results)
        self._update_status(result_count=len(results))
        return False

    def _show_results(self, results: List[Result]):
        self._results = list(results)
        for child in list(self._list.get_children()):
            self._list.remove(child)
        for name, path, kind in self._results:
            row = Gtk.ListBoxRow()
            row._path = path
            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            vbox.set_margin_top(4)
            vbox.set_margin_bottom(4)
            vbox.set_margin_start(6)
            vbox.set_margin_end(6)
            title = Gtk.Label(xalign=0)
            prefix = "📁 " if kind == "dir" else ""
            title.set_text(prefix + name)
            title.set_ellipsize(Pango.EllipsizeMode.END)
            path_lbl = Gtk.Label(xalign=0)
            path_lbl.set_text(path)
            path_lbl.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            path_lbl.get_style_context().add_class("stats-label")
            vbox.pack_start(title, False, False, 0)
            vbox.pack_start(path_lbl, False, False, 0)
            row.add(vbox)
            self._list.add(row)
        self._list.show_all()
        first = self._list.get_row_at_index(0)
        if first is not None:
            self._list.select_row(first)
            self._path_label.set_text(first._path)
        else:
            self._path_label.set_text("")

    def _on_row_selected(self, _list, row):
        if row is None:
            self._path_label.set_text("")
            return
        self._path_label.set_text(getattr(row, "_path", ""))

    def selected_path(self) -> Optional[str]:
        row = self._list.get_selected_row()
        if row is None:
            return None
        return getattr(row, "_path", None)

    def visible_results(self) -> List[Result]:
        return list(self._results)

    def set_query(self, text: str):
        self._entry.set_text(text)

    def open_selected(self):
        path = self.selected_path()
        if not path:
            return
        error = open_with_default_app(path)
        if error:
            self._status.set_text(error)
            return
        if self._on_opened:
            self._on_opened()
        else:
            self.request_close()

    def _update_status(self, result_count=None):
        query = self._entry.get_text().strip()
        if not self._index_ready:
            self._status.set_text("Indexando archivos…")
            return
        indexed = f"{self._indexed_count} elementos indexados"
        if not query:
            self._status.set_text(indexed + "  ·  escribe un nombre o una ruta")
            return
        if result_count is None:
            self._status.set_text(indexed)
            return
        if result_count == 0:
            self._status.set_text(f"Sin coincidencias  ·  {indexed}")
        else:
            self._status.set_text(f"{result_count} resultados  ·  {indexed}")

    def _move_selection(self, delta: int):
        row = self._list.get_selected_row()
        index = row.get_index() if row is not None else -1
        nxt = self._list.get_row_at_index(max(0, index + delta))
        if nxt is not None:
            self._list.select_row(nxt)
            nxt.grab_focus()
            self._entry.grab_focus()

    def _on_key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self.request_close()
            return True
        if event.keyval in (Gdk.KEY_Down, Gdk.KEY_KP_Down):
            self._move_selection(1)
            return True
        if event.keyval in (Gdk.KEY_Up, Gdk.KEY_KP_Up):
            self._move_selection(-1)
            return True
        return False


# Compatibility alias for older imports. The UI is a panel, not a window.
FileSearchWindow = FileSearchPanel


class FileSearchController:
    """Owns the index rebuild. The panel lives inside the task widget."""

    def __init__(self, index_db: str, roots=None, theme_apply: Optional[Callable] = None):
        self._index_db = index_db
        self._roots = roots
        self._theme_apply = theme_apply
        self._panel: Optional[FileSearchPanel] = None

    @property
    def index_db(self) -> str:
        return self._index_db

    @property
    def roots(self):
        return self._roots

    def bind_panel(self, panel: FileSearchPanel) -> None:
        self._panel = panel

    def start(self):
        panel = self.panel()
        if panel is not None:
            panel.start_rebuild()

    def show(self):
        if self._theme_apply:
            self._theme_apply()
        panel = self.panel()
        if panel is not None:
            panel.present_search()

    def panel(self) -> Optional[FileSearchPanel]:
        return self._panel

    def window(self):
        """No separate search window. Kept so overlay callers stay safe."""
        return None

    def shutdown(self):
        self._panel = None
