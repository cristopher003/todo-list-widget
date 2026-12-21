"""Folder tabs with create, rename, and delete."""

from gi.repository import Gtk, Gdk, GLib

from ..constants import DEFAULT_FOLDER, TODAY_FOLDER


class FolderBar(Gtk.ScrolledWindow):
    def __init__(self, on_select, on_add, on_rename, on_delete):
        super().__init__()
        self.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        self.set_min_content_height(32)

        self._on_select = on_select
        self._on_add = on_add
        self._on_rename = on_rename
        self._on_delete = on_delete
        self._editing = False

        self._box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self._box.set_margin_top(4)
        self._box.set_margin_bottom(4)
        self.add(self._box)

    def rebuild(self, folders, current_folder, task_counts):
        for child in self._box.get_children():
            self._box.remove(child)

        # Virtual "Today" button — always first, visually separated
        today_count = task_counts.get(TODAY_FOLDER, 0)
        today_btn = Gtk.Button(label=f"{TODAY_FOLDER} ({today_count})")
        today_btn.get_style_context().add_class("folder-btn")
        today_btn.get_style_context().add_class("folder-today")
        if current_folder == TODAY_FOLDER:
            today_btn.get_style_context().add_class("folder-active")
        today_btn.set_relief(Gtk.ReliefStyle.NONE)
        today_btn.connect("clicked", lambda b: self._on_select(TODAY_FOLDER))
        today_btn.connect("button-press-event", self._on_right_click, TODAY_FOLDER)
        self._box.pack_start(today_btn, False, False, 0)

        sep = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        sep.set_margin_start(4)
        sep.set_margin_end(4)
        self._box.pack_start(sep, False, False, 0)

        for fname in folders:
            count = task_counts.get(fname, 0)
            btn = Gtk.Button(label=f"{fname} ({count})")
            btn.get_style_context().add_class("folder-btn")
            if fname == current_folder:
                btn.get_style_context().add_class("folder-active")
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.connect("clicked", lambda b, f=fname: self._on_select(f))
            btn.connect("button-press-event", self._on_right_click, fname)
            self._box.pack_start(btn, False, False, 0)

        add_btn = Gtk.Button(label="+")
        add_btn.get_style_context().add_class("folder-add-btn")
        add_btn.set_relief(Gtk.ReliefStyle.NONE)
        add_btn.set_tooltip_text("Nueva carpeta")
        add_btn.connect("clicked", self._show_add_entry)
        self._box.pack_start(add_btn, False, False, 0)
        self._box.show_all()

    def update_counts(self, folders, current_folder, task_counts) -> bool:
        """Update tab labels/active state without destroying buttons.

        Returns False if the folder set changed and a full rebuild is needed.
        """
        children = [
            c for c in self._box.get_children()
            if isinstance(c, Gtk.Button) and c.get_label() not in (None, "+")
        ]
        expected = [TODAY_FOLDER] + list(folders)
        if len(children) != len(expected):
            return False
        today_count = task_counts.get(TODAY_FOLDER, 0)
        today_btn = children[0]
        if not (today_btn.get_label() or "").startswith(TODAY_FOLDER):
            return False
        today_btn.set_label(f"{TODAY_FOLDER} ({today_count})")
        ctx = today_btn.get_style_context()
        if current_folder == TODAY_FOLDER:
            ctx.add_class("folder-active")
        else:
            ctx.remove_class("folder-active")
        for btn, fname in zip(children[1:], folders):
            label = btn.get_label() or ""
            if not label.startswith(f"{fname} ("):
                return False
            count = task_counts.get(fname, 0)
            btn.set_label(f"{fname} ({count})")
            bctx = btn.get_style_context()
            if fname == current_folder:
                bctx.add_class("folder-active")
            else:
                bctx.remove_class("folder-active")
        return True

    def _on_right_click(self, widget, event, folder_name):
        if event.button != 3:
            return False
        # TODAY_FOLDER is a virtual folder \u2014 no rename or delete allowed
        if folder_name == TODAY_FOLDER:
            return True
        menu = Gtk.Menu()
        rename_item = Gtk.MenuItem(label="\u270f Renombrar")
        rename_item.connect("activate", lambda _: self._show_rename_entry(folder_name))
        menu.append(rename_item)
        if folder_name != DEFAULT_FOLDER:
            del_item = Gtk.MenuItem(label="\U0001f5d1 Eliminar carpeta")
            del_item.connect("activate", lambda _: self._on_delete(folder_name))
            menu.append(del_item)
        menu.show_all()
        menu.popup_at_pointer(event)
        return True

    def _show_add_entry(self, btn):
        self._editing = True
        for child in self._box.get_children():
            if isinstance(child, Gtk.Button) and child.get_label() == "+":
                self._box.remove(child)
                break
        entry = Gtk.Entry()
        entry.set_placeholder_text("Nombre...")
        entry.set_width_chars(10)
        entry.connect("activate", self._finish_add)
        entry.connect("focus-out-event", self._on_focus_out)
        entry.connect("key-press-event", self._on_key)
        self._box.pack_start(entry, False, False, 0)
        self._box.show_all()
        entry.grab_focus()

    def _finish_add(self, entry):
        if not self._editing:
            return
        self._editing = False
        name = entry.get_text().strip()
        if name:
            self._on_add(name)

    def _show_rename_entry(self, old_name):
        self._editing = True
        for child in self._box.get_children():
            if isinstance(child, Gtk.Button) and child.get_label() and old_name in child.get_label():
                pos = list(self._box.get_children()).index(child)
                self._box.remove(child)
                entry = Gtk.Entry()
                entry.set_text(old_name)
                entry.set_width_chars(10)
                entry.connect("activate", self._finish_rename, old_name)
                entry.connect("focus-out-event", self._on_focus_out)
                entry.connect("key-press-event", self._on_key)
                self._box.pack_start(entry, False, False, 0)
                self._box.reorder_child(entry, pos)
                self._box.show_all()
                entry.grab_focus()
                entry.select_region(0, -1)
                return

    def _finish_rename(self, entry, old_name):
        if not self._editing:
            return
        self._editing = False
        new_name = entry.get_text().strip()
        if new_name and new_name != old_name:
            self._on_rename(old_name, new_name)

    def _on_focus_out(self, entry, event):
        if self._editing:
            self._editing = False
            GLib.idle_add(self._on_select, None)
        return False

    def _on_key(self, entry, event):
        if event.keyval == Gdk.KEY_Escape:
            self._editing = False
            self._on_select(None)
            return True
        return False
