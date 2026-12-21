"""Notes panel component with list view and editor."""

from gi.repository import Gtk, GLib, Pango

from ..constants import (
    DEFAULT_FOLDER,
    NOTES_FILTER_ALL,
    NOTES_LIST_HEIGHT,
    NOTES_SAVE_DEBOUNCE_MS,
    NOTES_UNDO_MS,
    SEARCH_DEBOUNCE_MS,
)
from ..models import Note


class NotesPanel(Gtk.Box):
    def __init__(
        self,
        note_store,
        theme_manager,
        on_notes_changed=None,
        folder_provider=None,
    ):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.set_margin_start(8)
        self.set_margin_end(8)
        self.set_margin_top(4)
        self.set_margin_bottom(4)

        self._store = note_store
        self._theme = theme_manager
        self._on_notes_changed = on_notes_changed
        self._folder_provider = folder_provider  # callable -> list[str]
        self._search_query = ""
        self._folder_filter = NOTES_FILTER_ALL
        self._selected_index = None
        self._selected_id = None
        self._loading = False
        self._save_timeout_id = None
        self._search_timeout_id = None
        self._content_handler_id = None
        self._undo = None  # {"note": Note, "index": int}
        self._undo_timeout_id = None

        self._build_ui()
        self.show_all()
        self._undo_bar.hide()

    def _build_ui(self):
        # Undo banner
        self._undo_bar = Gtk.InfoBar()
        self._undo_bar.set_message_type(Gtk.MessageType.INFO)
        self._undo_bar.set_show_close_button(True)
        self._undo_bar.connect("response", self._on_undo_bar_response)
        undo_lbl = Gtk.Label(label="Nota eliminada")
        undo_lbl.set_halign(Gtk.Align.START)
        self._undo_label = undo_lbl
        content = self._undo_bar.get_content_area()
        content.add(undo_lbl)
        self._undo_bar.add_button("Deshacer", Gtk.ResponseType.OK)
        self.pack_start(self._undo_bar, False, False, 0)

        # Toolbar
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)

        self._search_entry = Gtk.Entry()
        self._search_entry.set_placeholder_text("Buscar en el bloc... (Ctrl+F)")
        self._search_entry.connect("changed", self._on_search_changed)
        toolbar.pack_start(self._search_entry, True, True, 0)

        add_btn = Gtk.Button.new_from_icon_name("list-add", Gtk.IconSize.BUTTON)
        add_btn.set_tooltip_text("Nueva nota (Ctrl+N)")
        add_btn.connect("clicked", self._on_add_note)
        toolbar.pack_start(add_btn, False, False, 0)

        export_btn = Gtk.Button.new_from_icon_name("document-save", Gtk.IconSize.BUTTON)
        export_btn.set_tooltip_text("Exportar a Markdown")
        export_btn.connect("clicked", self._on_export)
        toolbar.pack_start(export_btn, False, False, 0)

        delete_btn = Gtk.Button.new_from_icon_name("edit-delete", Gtk.IconSize.BUTTON)
        delete_btn.set_tooltip_text("Eliminar nota (se puede deshacer)")
        delete_btn.connect("clicked", self._on_delete_note)
        toolbar.pack_start(delete_btn, False, False, 0)

        self.pack_start(toolbar, False, False, 0)

        # Folder filter (list view)
        filter_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        filter_lbl = Gtk.Label(label="Ver:")
        filter_lbl.get_style_context().add_class("stats-label")
        filter_box.pack_start(filter_lbl, False, False, 0)

        self._filter_combo = Gtk.ComboBoxText()
        self._filter_combo.connect("changed", self._on_folder_filter_changed)
        filter_box.pack_start(self._filter_combo, True, True, 0)
        self.pack_start(filter_box, False, False, 0)

        # Vertical split: list on top, editor below
        paned = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        paned.set_wide_handle(True)
        self._paned = paned
        self.pack_start(paned, True, True, 0)

        list_sw = Gtk.ScrolledWindow()
        list_sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        list_sw.set_min_content_height(NOTES_LIST_HEIGHT)
        list_sw.set_size_request(-1, NOTES_LIST_HEIGHT)

        self._notes_list = Gtk.ListBox()
        self._notes_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._notes_list.connect("row-selected", self._on_note_selected)
        list_sw.add(self._notes_list)

        self._empty_label = Gtk.Label(label="No hay notas aquí.\nCtrl+N para crear una.")
        self._empty_label.get_style_context().add_class("stats-label")
        self._empty_label.set_justify(Gtk.Justification.CENTER)
        self._empty_label.set_margin_top(12)
        self._empty_label.set_no_show_all(True)
        list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        list_box.pack_start(list_sw, True, True, 0)
        list_box.pack_start(self._empty_label, True, True, 0)
        paned.pack1(list_box, False, False)

        editor_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

        self._title_entry = Gtk.Entry()
        self._title_entry.set_placeholder_text("Título de la nota")
        self._title_entry.connect("focus-out-event", self._on_title_focus_out)
        self._title_entry.connect("activate", self._on_title_activate)
        editor_box.pack_start(self._title_entry, False, False, 0)

        folder_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        folder_lbl = Gtk.Label(label="Carpeta:")
        folder_lbl.set_margin_start(4)
        folder_box.pack_start(folder_lbl, False, False, 0)

        self._folder_combo = Gtk.ComboBoxText()
        self._folder_combo.connect("changed", self._on_editor_folder_changed)
        folder_box.pack_start(self._folder_combo, True, True, 0)
        editor_box.pack_start(folder_box, False, False, 0)

        content_sw = Gtk.ScrolledWindow()
        content_sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        content_sw.set_hexpand(True)
        content_sw.set_vexpand(True)

        self._content_text = Gtk.TextView()
        self._content_text.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self._content_text.set_hexpand(True)
        self._content_text.set_vexpand(True)
        self._content_text.get_style_context().add_class("notes-editor")
        self._content_text.set_left_margin(6)
        self._content_text.set_right_margin(6)
        self._content_text.set_top_margin(6)
        self._content_text.set_bottom_margin(6)
        self._content_handler_id = self._content_text.get_buffer().connect(
            "changed", self._on_content_changed
        )
        self._content_text.connect("focus-out-event", self._on_content_focus_out)
        content_sw.add(self._content_text)
        editor_box.pack_start(content_sw, True, True, 0)

        self._info_label = Gtk.Label()
        self._info_label.get_style_context().add_class("stats-label")
        self._info_label.set_alignment(0, 0.5)
        self._info_label.set_ellipsize(Pango.EllipsizeMode.END)
        editor_box.pack_start(self._info_label, False, False, 0)

        paned.pack2(editor_box, True, False)
        paned.set_position(NOTES_LIST_HEIGHT)

        self._refresh()

    # --- Public API (window shortcuts) ---

    def new_note(self):
        self._on_add_note(None)

    def select_adjacent(self, delta: int) -> bool:
        """Move selection by delta among currently visible rows."""
        rows = self._notes_list.get_children()
        if not rows:
            return False
        ids = [row._note_id for row in rows]
        if self._selected_id in ids:
            pos = ids.index(self._selected_id)
        else:
            pos = 0 if delta > 0 else len(ids) - 1
            self._select_note_id(ids[pos])
            return True
        new_pos = pos + delta
        if new_pos < 0 or new_pos >= len(ids):
            return False
        self._select_note_id(ids[new_pos])
        return True

    def focus(self):
        if self.get_visible():
            self._title_entry.grab_focus()

    def focus_search(self):
        if self.get_visible():
            self._search_entry.grab_focus()

    def focus_list(self):
        if self.get_visible():
            self._notes_list.grab_focus()

    def open_note_index(self, index: int):
        """Reveal and select a note (clears folder filter if needed)."""
        note = self._store.get_note(index)
        if note is None:
            return
        if (
            self._folder_filter != NOTES_FILTER_ALL
            and note.folder != self._folder_filter
        ):
            self._folder_filter = NOTES_FILTER_ALL
        self._refresh()
        self._select_note(index)
        self._content_text.grab_focus()

    def prepare_hide(self):
        self._cancel_search_timeout()
        self._flush_pending_save()
        self._dismiss_undo(commit=True)
        if hasattr(self._store, "flush"):
            self._store.flush()

    def _available_folders(self):
        if self._folder_provider:
            return self._folder_provider()
        return self._store.get_folders()

    def _refresh(self):
        self._refresh_filter_combo()
        self._refresh_folder_combos()
        self._refresh_notes_list()
        self._update_editor()

    def _refresh_filter_combo(self):
        current = self._folder_filter
        folders = self._available_folders()
        self._loading = True
        try:
            self._filter_combo.remove_all()
            self._filter_combo.append(NOTES_FILTER_ALL, "Todas")
            for folder in folders:
                self._filter_combo.append(folder, folder)
            if current == NOTES_FILTER_ALL or current in folders:
                self._filter_combo.set_active_id(current)
            else:
                self._folder_filter = NOTES_FILTER_ALL
                self._filter_combo.set_active_id(NOTES_FILTER_ALL)
        finally:
            self._loading = False

    def _refresh_folder_combos(self):
        current_id = self._folder_combo.get_active_id()
        self._folder_combo.remove_all()
        folders = self._available_folders()
        for folder in folders:
            self._folder_combo.append(folder, folder)
        if current_id and current_id in folders:
            self._folder_combo.set_active_id(current_id)
        elif folders:
            self._folder_combo.set_active_id(folders[0])

    def _visible_notes(self):
        notes = self._store.search_notes_with_indices(self._search_query)
        if self._folder_filter != NOTES_FILTER_ALL:
            notes = [(i, n) for i, n in notes if n.folder == self._folder_filter]
        notes = list(notes)
        notes.sort(key=lambda pair: pair[1].sort_key)
        return notes

    def _sync_selection_from_id(self):
        if not self._selected_id:
            self._selected_index = None
            return
        self._selected_index = self._store.find_index_by_id(self._selected_id)

    def _refresh_notes_list(self):
        if self._try_refresh_notes_in_place():
            return
        for child in self._notes_list.get_children():
            self._notes_list.remove(child)

        visible = self._visible_notes()
        for real_index, note in visible:
            self._notes_list.add(self._make_note_row(real_index, note))

        self._notes_list.show_all()

        if visible:
            self._empty_label.hide()
        else:
            self._empty_label.show()

        self._reselect_visible_row()

    def _make_note_row(self, real_index, note):
        row = Gtk.ListBoxRow()
        row._note_index = real_index
        row._note_id = note.id

        row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        row_box.set_margin_start(4)
        row_box.set_margin_end(4)
        row_box.set_margin_top(2)
        row_box.set_margin_bottom(2)

        pin_btn = Gtk.Button()
        pin_btn.set_relief(Gtk.ReliefStyle.NONE)
        pin_btn.connect(
            "clicked",
            lambda b, nid=note.id: self._on_toggle_pin(nid),
        )
        row_box.pack_start(pin_btn, False, False, 0)
        row._pin_btn = pin_btn

        item_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        item_box.set_margin_start(2)
        item_box.set_margin_end(4)
        item_box.set_margin_top(2)
        item_box.set_margin_bottom(2)

        title_lbl = Gtk.Label(xalign=0)
        title_lbl.get_style_context().add_class("note-list-title")
        title_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        item_box.pack_start(title_lbl, False, False, 0)
        row._title_lbl = title_lbl

        folder_lbl = Gtk.Label(xalign=0)
        folder_lbl.get_style_context().add_class("note-list-folder")
        item_box.pack_start(folder_lbl, False, False, 0)
        row._folder_lbl = folder_lbl

        row_box.pack_start(item_box, True, True, 0)
        row.add(row_box)
        self._apply_note_to_row(row, real_index, note)
        return row

    def _apply_note_to_row(self, row, real_index, note):
        row._note_index = real_index
        row._note_id = note.id
        pin_btn = row._pin_btn
        pin_btn.set_label("📌" if note.pinned else "📍")
        pin_btn.set_tooltip_text(
            "Quitar de fijos" if note.pinned else "Fijar nota"
        )
        title_text = note.title
        if note.linked_task_id:
            title_text = "🔗 " + title_text
        if note.pinned:
            row._title_lbl.set_markup(
                f"<b>{GLib.markup_escape_text(title_text)}</b>"
            )
        else:
            row._title_lbl.set_text(title_text)
        row._folder_lbl.set_text(note.folder)

    def _try_refresh_notes_in_place(self) -> bool:
        visible = self._visible_notes()
        rows = self._notes_list.get_children()
        current_ids = [getattr(row, "_note_id", None) for row in rows]
        expected_ids = [note.id for _, note in visible]
        if current_ids != expected_ids:
            return False
        for row, (real_index, note) in zip(rows, visible):
            self._apply_note_to_row(row, real_index, note)
        if visible:
            self._empty_label.hide()
        else:
            self._empty_label.show()
        self._reselect_visible_row()
        return True

    def _reselect_visible_row(self):
        self._sync_selection_from_id()
        if self._selected_id is not None:
            for row in self._notes_list.get_children():
                if getattr(row, "_note_id", None) == self._selected_id:
                    self._notes_list.select_row(row)
                    return
            self._selected_id = None
            self._selected_index = None
            self._update_editor()

    def _on_toggle_pin(self, note_id):
        self._flush_pending_save()
        index = self._store.find_index_by_id(note_id)
        if index is None:
            return True
        self._store.toggle_pin(index)
        if not self._try_refresh_notes_in_place():
            self._refresh_notes_list()
        if self._selected_id == note_id:
            self._update_editor()
        if self._on_notes_changed:
            self._on_notes_changed()
        return True
    def _with_loading(self, fn):
        self._loading = True
        try:
            fn()
        finally:
            self._loading = False

    def _update_editor(self):
        def _load():
            self._sync_selection_from_id()
            if self._selected_index is not None:
                note = self._store.get_note(self._selected_index)
                if note:
                    self._title_entry.set_text(note.title)
                    buf = self._content_text.get_buffer()
                    if self._content_handler_id is not None:
                        buf.handler_block(self._content_handler_id)
                    try:
                        buf.set_text(note.content)
                    finally:
                        if self._content_handler_id is not None:
                            buf.handler_unblock(self._content_handler_id)
                    self._folder_combo.set_active_id(note.folder)
                    self._update_info_label(note)
                else:
                    self._clear_editor()
            else:
                self._clear_editor()

        self._with_loading(_load)

    def _clear_editor(self):
        self._title_entry.set_text("")
        buf = self._content_text.get_buffer()
        if self._content_handler_id is not None:
            buf.handler_block(self._content_handler_id)
        try:
            buf.set_text("")
        finally:
            if self._content_handler_id is not None:
                buf.handler_unblock(self._content_handler_id)
        self._info_label.set_text("")

    def _update_info_label(self, note):
        if note:
            created = note.created[:10] if note.created else ""
            modified = note.modified[:10] if note.modified else ""
            parts = [f"Creado: {created}", f"Modificado: {modified}"]
            if note.linked_task_id:
                parts.append("Ligada a una tarea")
            self._info_label.set_text(" | ".join(parts))

    def _select_note(self, index):
        note = self._store.get_note(index)
        if note is None:
            return
        self._select_note_id(note.id)

    def _select_note_id(self, note_id):
        self._flush_pending_save()
        self._selected_id = note_id
        self._sync_selection_from_id()
        self._update_editor()
        for row in self._notes_list.get_children():
            if getattr(row, "_note_id", None) == note_id:
                self._notes_list.select_row(row)
                break

    def _cancel_search_timeout(self):
        if self._search_timeout_id is not None:
            GLib.source_remove(self._search_timeout_id)
            self._search_timeout_id = None

    def _apply_search(self):
        self._search_timeout_id = None
        self._refresh_notes_list()
        return False

    # --- Events ---

    def _on_search_changed(self, entry):
        self._search_query = entry.get_text()
        self._cancel_search_timeout()
        self._search_timeout_id = GLib.timeout_add(
            SEARCH_DEBOUNCE_MS, self._apply_search
        )

    def _on_folder_filter_changed(self, combo):
        if self._loading:
            return
        active = combo.get_active_id()
        if active is None:
            return
        self._folder_filter = active
        self._refresh_notes_list()

    def _on_note_selected(self, listbox, row):
        if row is None:
            return
        if self._selected_id == getattr(row, "_note_id", None):
            return
        self._select_note_id(row._note_id)

    def _default_new_folder(self):
        if self._folder_filter != NOTES_FILTER_ALL:
            return self._folder_filter
        return self._folder_combo.get_active_id() or DEFAULT_FOLDER

    def _on_add_note(self, btn):
        folder = self._default_new_folder()
        new_note = Note(title="Nueva Nota", content="", folder=folder)
        self._store.add(new_note)
        new_index = len(self._store.notes) - 1
        # If filter would hide the new note, switch to that folder / all
        if (
            self._folder_filter != NOTES_FILTER_ALL
            and self._folder_filter != folder
        ):
            self._folder_filter = folder
        self._refresh_filter_combo()
        self._refresh_folder_combos()
        self._refresh_notes_list()
        self._select_note_id(new_note.id)
        self._title_entry.grab_focus()
        self._title_entry.select_region(0, -1)
        if self._on_notes_changed:
            self._on_notes_changed()

    def _on_title_focus_out(self, entry, event):
        self._on_title_changed(entry)
        return False

    def _on_title_activate(self, entry):
        self._on_title_changed(entry)
        self._content_text.grab_focus()

    def _on_title_changed(self, entry):
        if self._loading or self._selected_id is None:
            return
        self._sync_selection_from_id()
        if self._selected_index is None:
            return
        new_title = entry.get_text().strip()
        if new_title:
            self._store.update_note(self._selected_index, title=new_title)
            if not self._try_refresh_notes_in_place():
                self._refresh_notes_list()
            if self._on_notes_changed:
                self._on_notes_changed()

    def _on_editor_folder_changed(self, combo):
        if self._loading or self._selected_id is None:
            return
        self._sync_selection_from_id()
        if self._selected_index is None:
            return
        new_folder = combo.get_active_id()
        if new_folder:
            self._store.update_note(self._selected_index, folder=new_folder)
            self._refresh_filter_combo()
            self._refresh_folder_combos()
            if not self._try_refresh_notes_in_place():
                self._refresh_notes_list()
            if self._on_notes_changed:
                self._on_notes_changed()

    def _cancel_save_timeout(self):
        if self._save_timeout_id is not None:
            GLib.source_remove(self._save_timeout_id)
            self._save_timeout_id = None

    def _flush_pending_save(self):
        self._cancel_save_timeout()
        if self._selected_id is not None and not self._loading:
            self._save_content_now()

    def _save_content_now(self):
        if self._selected_id is None or self._loading:
            return
        self._sync_selection_from_id()
        if self._selected_index is None:
            return
        buffer = self._content_text.get_buffer()
        new_content = buffer.get_text(
            buffer.get_start_iter(), buffer.get_end_iter(), False
        )
        note = self._store.get_note(self._selected_index)
        if note is None or note.content == new_content:
            return
        self._store.update_note(self._selected_index, content=new_content)
        note = self._store.get_note(self._selected_index)
        if note:
            self._update_info_label(note)
        if self._on_notes_changed:
            self._on_notes_changed()

    def _on_content_focus_out(self, textview, event):
        self._flush_pending_save()
        return False

    def _on_content_changed(self, textview=None):
        if self._loading or self._selected_id is None:
            return
        self._cancel_save_timeout()
        self._save_timeout_id = GLib.timeout_add(
            NOTES_SAVE_DEBOUNCE_MS, self._debounced_save
        )

    def _debounced_save(self):
        self._save_timeout_id = None
        self._save_content_now()
        return False

    def _toplevel(self):
        top = self.get_toplevel()
        return top if isinstance(top, Gtk.Window) else None

    # --- Delete + undo ---

    def _on_delete_note(self, btn):
        if self._selected_id is None:
            return
        self._flush_pending_save()
        self._sync_selection_from_id()
        index = self._selected_index
        if index is None:
            return
        note = self._store.get_note(index)
        if note is None:
            return

        removed = self._store.remove(index)
        if removed is None:
            return

        self._dismiss_undo(commit=True)
        self._undo = {"note": removed, "index": index}
        title = (removed.title or "Sin título")[:40]
        self._undo_label.set_text(f"«{title}» eliminada")
        self._undo_bar.show_all()
        self._undo_timeout_id = GLib.timeout_add(
            NOTES_UNDO_MS, self._undo_expired
        )

        self._selected_id = None
        self._selected_index = None
        self._clear_editor()
        self._refresh_filter_combo()
        self._refresh_notes_list()
        if self._on_notes_changed:
            self._on_notes_changed()

    def _undo_expired(self):
        self._undo_timeout_id = None
        self._undo = None
        self._undo_bar.hide()
        return False

    def _on_undo_bar_response(self, bar, response_id):
        if response_id == Gtk.ResponseType.OK:
            self._perform_undo()
        else:
            self._dismiss_undo(commit=True)

    def _perform_undo(self):
        if not self._undo:
            self._undo_bar.hide()
            return
        data = self._undo
        self._undo = None
        if self._undo_timeout_id is not None:
            GLib.source_remove(self._undo_timeout_id)
            self._undo_timeout_id = None
        self._undo_bar.hide()

        self._store.insert(data["index"], data["note"])
        self._refresh_filter_combo()
        self._refresh_folder_combos()
        self._refresh_notes_list()
        self._select_note_id(data["note"].id)
        if self._on_notes_changed:
            self._on_notes_changed()

    def _dismiss_undo(self, commit=True):
        if self._undo_timeout_id is not None:
            GLib.source_remove(self._undo_timeout_id)
            self._undo_timeout_id = None
        self._undo = None
        self._undo_bar.hide()

    def _on_export(self, btn):
        if self._selected_id is None:
            return
        self._sync_selection_from_id()
        note = self._store.get_note(self._selected_index) if self._selected_index is not None else None
        if note is None:
            return
        self._flush_pending_save()
        self._sync_selection_from_id()

        dialog = Gtk.FileChooserDialog(
            title="Exportar nota como Markdown",
            parent=self._toplevel(),
            action=Gtk.FileChooserAction.SAVE,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_SAVE, Gtk.ResponseType.ACCEPT,
        )
        dialog.set_current_name(note.title + ".md")
        response = dialog.run()
        file_path = dialog.get_filename()
        dialog.destroy()
        if response == Gtk.ResponseType.ACCEPT and file_path:
            self._store.export_to_markdown(self._selected_index, file_path)
