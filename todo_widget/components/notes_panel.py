"""Notes panel component with list view and editor."""

from gi.repository import Gtk, Gdk, Pango

from ..constants import DEFAULT_FOLDER
from ..models import Note


class NotesPanel(Gtk.Box):
    def __init__(self, note_store, theme_manager, on_notes_changed=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.set_margin_start(8)
        self.set_margin_end(8)
        self.set_margin_top(4)
        self.set_margin_bottom(4)
        
        self._store = note_store
        self._theme = theme_manager
        self._on_notes_changed = on_notes_changed
        self._search_query = ""
        self._selected_index = None
        self._current_folder = None
        
        self._build_ui()
        self.show_all()


    def _build_ui(self):
        # Toolbar
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        
        self._search_entry = Gtk.Entry()
        self._search_entry.set_placeholder_text("Buscar notas...")
        self._search_entry.connect("changed", self._on_search_changed)
        toolbar.pack_start(self._search_entry, True, True, 0)
        
        add_btn = Gtk.Button.new_from_icon_name("list-add", Gtk.IconSize.BUTTON)
        add_btn.set_tooltip_text("Nueva nota")
        add_btn.connect("clicked", self._on_add_note)
        toolbar.pack_start(add_btn, False, False, 0)
        
        export_btn = Gtk.Button.new_from_icon_name("document-save", Gtk.IconSize.BUTTON)
        export_btn.set_tooltip_text("Exportar a Markdown")
        export_btn.connect("clicked", self._on_export)
        toolbar.pack_start(export_btn, False, False, 0)
        
        delete_btn = Gtk.Button.new_from_icon_name("edit-delete", Gtk.IconSize.BUTTON)
        delete_btn.set_tooltip_text("Eliminar nota")
        delete_btn.connect("clicked", self._on_delete_note)
        toolbar.pack_start(delete_btn, False, False, 0)
        
        self.pack_start(toolbar, False, False, 0)
        
        # Paned for list and editor
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        paned.set_position(150)
        self.pack_start(paned, True, True, 0)
        
        # Left: Notes list
        list_sw = Gtk.ScrolledWindow()
        list_sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        list_sw.set_min_content_width(120)
        
        self._notes_list = Gtk.ListBox()
        self._notes_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._notes_list.connect("row-selected", self._on_note_selected)
        list_sw.add(self._notes_list)
        
        paned.pack1(list_sw, True, False)
        
        # Right: Editor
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
        content_sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self._content_text = Gtk.TextView()
        self._content_text.set_wrap_mode(Gtk.WrapMode.WORD)
        self._content_text.get_style_context().add_class("notes-editor")
        self._content_text.set_left_margin(6)
        self._content_text.set_right_margin(6)
        self._content_text.set_top_margin(6)
        self._content_text.set_bottom_margin(6)
        self._content_text.get_buffer().connect("changed", self._on_content_changed)
        self._content_text.connect("focus-out-event", self._on_content_focus_out)
        content_sw.add(self._content_text)

        editor_box.pack_start(content_sw, True, True, 0)
        
        self._info_label = Gtk.Label()
        self._info_label.get_style_context().add_class("stats-label")
        self._info_label.set_alignment(0, 0.5)
        editor_box.pack_start(self._info_label, False, False, 0)
        
        paned.pack2(editor_box, True, False)
        
        self._refresh()
    
    def _refresh(self):
        self._refresh_folder_combos()
        self._refresh_notes_list()
        self._update_editor()
    
    def _refresh_folder_combos(self):
        current_id = self._folder_combo.get_active_id()
        self._folder_combo.remove_all()
        
        folders = self._store.get_folders()
        for folder in folders:
            self._folder_combo.append(folder, folder)
        
        if current_id and current_id in folders:
            self._folder_combo.set_active_id(current_id)
        elif folders:
            self._folder_combo.set_active_id(folders[0])
    
    def _refresh_notes_list(self):
        for child in self._notes_list.get_children():
            self._notes_list.remove(child)
        
        notes = self._store.notes
        
        if self._search_query:
            query_lower = self._search_query.lower()
            notes = [n for n in notes 
                     if query_lower in n.title.lower() 
                     or query_lower in n.content.lower()]
        
        for note in notes:
            real_index = self._store.notes.index(note)

            row = Gtk.ListBoxRow()
            row._note_index = real_index

            item_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            item_box.set_margin_start(6)
            item_box.set_margin_end(6)
            item_box.set_margin_top(4)
            item_box.set_margin_bottom(4)

            title_lbl = Gtk.Label(label=note.title, xalign=0)
            title_lbl.get_style_context().add_class("note-list-title")
            title_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            item_box.pack_start(title_lbl, False, False, 0)

            folder_lbl = Gtk.Label(label=note.folder, xalign=0)
            folder_lbl.get_style_context().add_class("note-list-folder")
            item_box.pack_start(folder_lbl, False, False, 0)

            row.add(item_box)
            self._notes_list.add(row)
        
        self._notes_list.show_all()
    
    def _update_editor(self):
        if self._selected_index is not None:
            note = self._store.get_note(self._selected_index)
            if note:
                self._title_entry.set_text(note.title)
                self._content_text.get_buffer().set_text(note.content)
                self._folder_combo.set_active_id(note.folder)
                self._update_info_label(note)
            else:
                self._clear_editor()
        else:
            self._clear_editor()
    
    def _clear_editor(self):
        self._title_entry.set_text("")
        self._content_text.get_buffer().set_text("")
        self._info_label.set_text("")
    
    def _update_info_label(self, note):
        if note:
            created = note.created[:10] if note.created else ""
            modified = note.modified[:10] if note.modified else ""
            self._info_label.set_text("Creado: " + created + " | Modificado: " + modified)
    
    def _select_note(self, index):
        self._selected_index = index
        self._update_editor()
        
        for row in self._notes_list.get_children():
            if row._note_index == index:
                self._notes_list.select_row(row)
                break
    
    def _on_search_changed(self, entry):
        self._search_query = entry.get_text()
        self._refresh_notes_list()
    
    def _on_folder_filter_changed(self, combo):
        self._refresh_notes_list()
    
    def _on_note_selected(self, listbox, row):
        if row is None:
            return
        self._select_note(row._note_index)
    
    def _on_add_note(self, btn):
        folder = self._folder_combo.get_active_id() or DEFAULT_FOLDER
        new_note = Note(
            title="Nueva Nota",
            content="",
            folder=folder,
        )
        self._store.add(new_note)
        
        new_index = len(self._store.notes) - 1
        self._select_note(new_index)
        
        if self._on_notes_changed:
            self._on_notes_changed()
    
    def _on_title_focus_out(self, entry, event):
        self._on_title_changed(entry)
        return False
    
    def _on_title_activate(self, entry):
        self._on_title_changed(entry)
    
    def _on_title_changed(self, entry):
        if self._selected_index is None:
            return
        new_title = entry.get_text().strip()
        if new_title:
            self._store.update_note(self._selected_index, title=new_title)
            self._refresh_notes_list()
            if self._on_notes_changed:
                self._on_notes_changed()
    
    def _on_editor_folder_changed(self, combo):
        if self._selected_index is None:
            return
        new_folder = combo.get_active_id()
        if new_folder:
            self._store.update_note(self._selected_index, folder=new_folder)
            self._refresh_folder_combos()
            if self._on_notes_changed:
                self._on_notes_changed()
    
    def _on_content_focus_out(self, textview, event):
        self._on_content_changed(textview)
        return False
    
    def _on_content_changed(self, textview=None):
        if self._selected_index is None:
            return
        
        buffer = self._content_text.get_buffer()
        new_content = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
        
        self._store.update_note(self._selected_index, content=new_content)
        
        note = self._store.get_note(self._selected_index)
        if note:
            self._update_info_label(note)
        
        if self._on_notes_changed:
            self._on_notes_changed()
    
    def _on_delete_note(self, btn):
        if self._selected_index is None:
            return
        
        dialog = Gtk.MessageDialog(
            None,
            Gtk.DialogFlags.MODAL,
            Gtk.MessageType.WARNING,
            Gtk.ButtonsType.OK_CANCEL,
            "¿Eliminar esta nota?"
        )
        dialog.format_secondary_text("Esta accion no se puede deshacer.")
        response = dialog.run()
        dialog.destroy()
        
        if response == Gtk.ResponseType.OK:
            self._store.remove(self._selected_index)
            self._selected_index = None
            self._clear_editor()
            self._refresh_notes_list()
            
            if self._on_notes_changed:
                self._on_notes_changed()
    
    def _on_export(self, btn):
        if self._selected_index is None:
            return
        
        note = self._store.get_note(self._selected_index)
        if note is None:
            return
        
        dialog = Gtk.FileChooserDialog(
            title="Exportar nota como Markdown",
            parent=None,
            action=Gtk.FileChooserAction.SAVE,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_SAVE, Gtk.ResponseType.ACCEPT,
        )
        
        suggested_name = note.title + ".md"
        dialog.set_current_name(suggested_name)
        
        response = dialog.run()
        file_path = dialog.get_filename()
        dialog.destroy()
        
        if response == Gtk.ResponseType.ACCEPT and file_path:
            self._store.export_to_markdown(self._selected_index, file_path)
    
    def toggle(self):
        if self.get_visible():
            self.hide()
        else:
            self.show()
            self._refresh()
    
    def focus(self):
        if self.get_visible():
            self._title_entry.grab_focus()
