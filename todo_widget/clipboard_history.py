"""Clipboard watcher and history panel.

Watching does not depend on the task widget being visible. Image PNG encode
and disk writes run off the GTK thread and return with GLib.idle_add.
"""

from __future__ import annotations

import os
import threading
from typing import Callable, List, Optional

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from .clipboard_store import ClipboardStore, default_clipboard_dir
from .constants import (
    CLIPBOARD_IMAGE_MAX_PIXELS,
    CLIPBOARD_SEARCH_DEBOUNCE_MS,
    CLIPBOARD_THUMB_SIZE,
)

IMAGE_TARGET_NAMES = {
    "image/png",
    "image/jpeg",
    "image/bmp",
    "image/tiff",
    "image/gif",
    "image/x-bmp",
    "image/x-png",
}


def run_off_gtk(work: Callable, on_done: Callable, name: str = "todo-clipboard") -> threading.Thread:
    """Run work() on a daemon thread and deliver (result, error) via idle_add."""

    def worker():
        result = None
        error = None
        try:
            result = work()
        except Exception as exc:  # noqa: BLE001 — surface encode/disk failures
            error = exc
        GLib.idle_add(_deliver, on_done, result, error)

    thread = threading.Thread(target=worker, name=name, daemon=True)
    thread.start()
    return thread


def _deliver(on_done, result, error):
    on_done(result, error)
    return False


def _pixbuf_png_bytes(pixbuf: GdkPixbuf.Pixbuf) -> bytes:
    ok, buf = pixbuf.save_to_bufferv("png", [], [])
    if not ok:
        raise RuntimeError("No se pudo codificar la imagen del portapapeles.")
    return bytes(buf)


def _thumb_png_bytes(pixbuf: GdkPixbuf.Pixbuf, size: int = CLIPBOARD_THUMB_SIZE) -> bytes:
    width = pixbuf.get_width()
    height = pixbuf.get_height()
    if width < 1 or height < 1:
        return _pixbuf_png_bytes(pixbuf)
    scale = min(size / float(width), size / float(height), 1.0)
    thumb_w = max(1, int(width * scale))
    thumb_h = max(1, int(height * scale))
    scaled = pixbuf.scale_simple(thumb_w, thumb_h, GdkPixbuf.InterpType.BILINEAR)
    return _pixbuf_png_bytes(scaled or pixbuf)


def _pixbuf_fingerprint(pixbuf: GdkPixbuf.Pixbuf) -> tuple:
    pixels = pixbuf.get_pixels() or b""
    sample = pixels[:2048] + pixels[-2048:] if len(pixels) > 4096 else pixels
    return (
        int(pixbuf.get_width()),
        int(pixbuf.get_height()),
        int(pixbuf.get_rowstride()),
        len(pixels),
        hash(sample),
    )


def _targets_have_image(atoms) -> bool:
    if not atoms:
        return False
    for atom in atoms:
        name = atom.name() if hasattr(atom, "name") else str(atom)
        if name in IMAGE_TARGET_NAMES or name.startswith("image/"):
            return True
    return False


class ClipboardWatcher:
    """Listen to CLIPBOARD owner-change for the lifetime of the process."""

    def __init__(
        self,
        store: ClipboardStore,
        on_changed: Optional[Callable[[], None]] = None,
    ):
        self.store = store
        self._on_changed = on_changed
        self._clipboard = None
        self._owner_handler = None
        self._debounce_id = None
        self._poll_id = None
        self._busy = False
        self._suppress = False
        self.last_image_save_thread: Optional[str] = None
        self.last_error: Optional[str] = None
        self.capture_count = 0
        self._bump_duplicates = True
        self._last_image_fp = None

    def start(self) -> None:
        self._clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        self._owner_handler = self._clipboard.connect("owner-change", self._on_owner_change)
        self.capture_now()
        # Safety net if an owner-change is missed while the widget is hidden.
        self._poll_id = GLib.timeout_add(1200, self._on_poll)

    def stop(self) -> None:
        if self._debounce_id is not None:
            GLib.source_remove(self._debounce_id)
            self._debounce_id = None
        if self._poll_id is not None:
            GLib.source_remove(self._poll_id)
            self._poll_id = None
        if self._clipboard is not None and self._owner_handler is not None:
            try:
                self._clipboard.disconnect(self._owner_handler)
            except Exception:
                pass
        self._owner_handler = None

    def capture_now(self, bump: bool = True) -> None:
        if self._clipboard is None or self._suppress:
            return
        self._bump_duplicates = bump
        self._clipboard.request_targets(self._on_targets)

    def ingest_text(self, text: Optional[str], bump: bool = True) -> None:
        before = [(item.get("id"), item.get("created")) for item in self.store.items()]
        item = self.store.add_text(text, bump=bump)
        if item is None:
            return
        after = [(row.get("id"), row.get("created")) for row in self.store.items()]
        if after != before:
            self.capture_count += 1
            self._notify()

    def ingest_pixbuf(self, pixbuf: Optional[GdkPixbuf.Pixbuf]) -> None:
        if pixbuf is None:
            return
        self._save_pixbuf_async(pixbuf)

    def copy_item(self, item_id: str, on_done: Optional[Callable] = None) -> None:
        payload = self.store.payload(item_id)
        if payload is None:
            if on_done:
                on_done(False, "Ese elemento ya no está en el historial.")
            return
        kind, value = payload
        clipboard = self._clipboard or Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        if kind == "text":
            self._suppress = True
            clipboard.set_text(value, -1)
            clipboard.store()
            GLib.timeout_add(250, self._clear_suppress)
            if on_done:
                on_done(True, None)
            return

        def work():
            return GdkPixbuf.Pixbuf.new_from_file(value)

        def done(pixbuf, error):
            if error or pixbuf is None:
                if on_done:
                    on_done(False, str(error) if error else "No se pudo leer la imagen.")
                return
            self._suppress = True
            clipboard.set_image(pixbuf)
            clipboard.store()
            GLib.timeout_add(250, self._clear_suppress)
            if on_done:
                on_done(True, None)

        run_off_gtk(work, done)

    def _clear_suppress(self):
        self._suppress = False
        return False

    def _on_owner_change(self, _clipboard, _event=None):
        if self._suppress:
            return
        if self._debounce_id is not None:
            GLib.source_remove(self._debounce_id)
        self._debounce_id = GLib.timeout_add(80, self._debounced_capture)

    def _debounced_capture(self):
        self._debounce_id = None
        self.capture_now(bump=True)
        return False

    def _on_poll(self):
        if not self._busy and not self._suppress:
            self.capture_now(bump=False)
        return True

    def _on_targets(self, clipboard, atoms, _n_atoms=None):
        if self._suppress:
            return
        if _targets_have_image(atoms):
            clipboard.request_image(self._on_image)
            return
        clipboard.request_text(self._on_text)

    def _on_text(self, _clipboard, text):
        if self._suppress:
            return
        self.ingest_text(text, bump=self._bump_duplicates)

    def _on_image(self, clipboard, pixbuf):
        if self._suppress:
            return
        if pixbuf is None:
            clipboard.request_text(self._on_text)
            return
        self._save_pixbuf_async(pixbuf)

    def _save_pixbuf_async(self, pixbuf: GdkPixbuf.Pixbuf) -> None:
        width = int(pixbuf.get_width())
        height = int(pixbuf.get_height())
        if width < 1 or height < 1:
            return
        if width * height > CLIPBOARD_IMAGE_MAX_PIXELS:
            self.last_error = "Imagen demasiado grande para el historial."
            return
        fingerprint = _pixbuf_fingerprint(pixbuf)
        if not self._bump_duplicates and fingerprint == self._last_image_fp:
            return
        copied = pixbuf.copy()
        self._busy = True
        bump = self._bump_duplicates

        def work():
            thread_name = threading.current_thread().name
            png_bytes = _pixbuf_png_bytes(copied)
            thumb_bytes = _thumb_png_bytes(copied)
            before = [(row.get("id"), row.get("created")) for row in self.store.items()]
            item = self.store.add_image_png(
                png_bytes, width, height, thumb_png=thumb_bytes, bump=bump,
            )
            after = [(row.get("id"), row.get("created")) for row in self.store.items()]
            return item, thread_name, before != after

        def done(result, error):
            self._busy = False
            if error:
                self.last_error = str(error)
                return
            item, thread_name, changed = result
            self.last_image_save_thread = thread_name
            self._last_image_fp = fingerprint
            if item is not None and changed:
                self.capture_count += 1
                self._notify()

        run_off_gtk(work, done)

    def _notify(self) -> None:
        if self._on_changed:
            self._on_changed()


class ClipboardHistoryPanel(Gtk.Box):
    """Compact history list packed into the widget. Image preview can enlarge it."""

    def __init__(
        self,
        store: ClipboardStore,
        watcher: ClipboardWatcher,
        on_close=None,
        on_preview_changed=None,
    ):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_margin_start(4)
        self.set_margin_end(4)
        self.set_margin_top(4)
        self.set_margin_bottom(4)
        self._store = store
        self._watcher = watcher
        self._on_close = on_close
        self._on_preview_changed = on_preview_changed
        self._debounce_id = None
        self._rows: List[dict] = []
        self._previewing_image = False

        self.connect("key-press-event", self._on_key_press)
        self.set_can_focus(True)
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        title = Gtk.Label(label="Historial del portapapeles", xalign=0)
        title.get_style_context().add_class("header-label")
        header.pack_start(title, True, True, 0)
        back_btn = Gtk.Button(label="Volver")
        back_btn.set_tooltip_text("Volver a las tareas (Esc)")
        back_btn.connect("clicked", lambda *_: self.request_close())
        header.pack_end(back_btn, False, False, 0)
        self.pack_start(header, False, False, 0)

        self._entry = Gtk.SearchEntry()
        self._entry.set_placeholder_text("Buscar en el historial…")
        self._entry.connect("search-changed", self._on_search_changed)
        self._entry.connect("key-press-event", self._on_key_press)
        self.pack_start(self._entry, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(160)
        self._list = Gtk.ListBox()
        self._list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._list.connect("row-activated", self._on_row_activated)
        self._list.connect("row-selected", self._on_row_selected)
        self._list.connect("key-press-event", self._on_key_press)
        scroll.add(self._list)
        self.pack_start(scroll, True, True, 0)

        self._preview_frame = Gtk.Frame()
        self._preview_frame.set_no_show_all(True)
        self._preview = Gtk.Image()
        self._preview.set_margin_top(6)
        self._preview.set_margin_bottom(6)
        self._preview.set_margin_start(6)
        self._preview.set_margin_end(6)
        self._preview_frame.add(self._preview)
        self.pack_start(self._preview_frame, True, True, 0)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._copy_btn = Gtk.Button(label="Copiar")
        self._copy_btn.connect("clicked", lambda *_: self.copy_selected())
        self._pin_btn = Gtk.Button(label="Fijar")
        self._pin_btn.connect("clicked", lambda *_: self.toggle_pin_selected())
        actions.pack_start(self._copy_btn, False, False, 0)
        actions.pack_start(self._pin_btn, False, False, 0)
        self.pack_start(actions, False, False, 0)

        delete_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._delete_btn = Gtk.Button(label="Borrar")
        self._delete_btn.set_tooltip_text("Borrar la entrada seleccionada (Supr)")
        self._delete_btn.connect("clicked", lambda *_: self.delete_selected())
        self._clear_btn = Gtk.Button(label="Vaciar historial")
        self._clear_btn.set_tooltip_text(
            "Borra las entradas que no están fijadas. Las fijadas se quedan."
        )
        self._clear_btn.connect("clicked", lambda *_: self.clear_history())
        delete_row.pack_start(self._delete_btn, False, False, 0)
        delete_row.pack_start(self._clear_btn, False, False, 0)
        self.pack_start(delete_row, False, False, 0)

        self._status = Gtk.Label(label="")
        self._status.set_xalign(0)
        self._status.set_line_wrap(True)
        self.pack_start(self._status, False, False, 0)

    def present_history(self):
        self.refresh()
        # no_show_all keeps the panel hidden at widget startup; lift it to show.
        self.set_no_show_all(False)
        self.show_all()
        self.set_no_show_all(True)
        if not self._previewing_image:
            self._preview_frame.hide()
        self._entry.grab_focus()

    def focus_search(self):
        self._entry.grab_focus()

    def request_close(self):
        self.hide_preview()
        if self._on_close:
            self._on_close()

    def previewing_image(self) -> bool:
        return self._previewing_image

    def hide_preview(self):
        if not self._previewing_image:
            self._preview_frame.hide()
            return
        self._previewing_image = False
        self._preview_frame.hide()
        self._preview.clear()
        if self._on_preview_changed:
            self._on_preview_changed(False)

    def set_query(self, text: str):
        self._entry.set_text(text)

    def visible_items(self) -> List[dict]:
        return list(self._rows)

    def selected_id(self) -> Optional[str]:
        row = self._list.get_selected_row()
        if row is None:
            return None
        return getattr(row, "_item_id", None)

    def refresh(self):
        query = self._entry.get_text() if hasattr(self, "_entry") else ""
        self._rows = self._store.search(query)
        for child in list(self._list.get_children()):
            self._list.remove(child)
        for item in self._rows:
            self._list.add(self._make_row(item))
        self._list.show_all()
        first = self._list.get_row_at_index(0)
        if first is not None:
            self._list.select_row(first)
        else:
            self.hide_preview()
        self._update_status()
        self._sync_pin_label()
        self._sync_delete_actions()
        self._sync_preview()

    def copy_selected(self):
        item_id = self.selected_id()
        if not item_id:
            self._status.set_text("No hay un elemento seleccionado.")
            return

        def done(ok, error):
            if ok:
                self._status.set_text("Copiado al portapapeles.")
            else:
                self._status.set_text(error or "No se pudo copiar.")

        self._watcher.copy_item(item_id, on_done=done)

    def toggle_pin_selected(self):
        item_id = self.selected_id()
        if not item_id:
            return
        item = self._store.get(item_id)
        if item is None:
            return
        self._store.set_pinned(item_id, not item.get("pinned"))
        self.refresh()

    def remove_selected(self):
        self.delete_selected()

    def delete_selected(self):
        item_id = self.selected_id()
        if not item_id:
            self._status.set_text("No hay un elemento seleccionado.")
            return
        self.delete_item(item_id)

    def delete_item(self, item_id: str):
        if not item_id:
            return
        if not self._store.remove(item_id):
            self._status.set_text("Ese elemento ya no está en el historial.")
            self.refresh()
            return
        self.refresh()
        self._status.set_text("Entrada borrada.")

    def clear_history(self, confirm: bool = True):
        unpinned = [item for item in self._store.items() if not item.get("pinned")]
        if not unpinned:
            self._status.set_text("No hay entradas sin fijar para vaciar.")
            self._sync_delete_actions()
            return 0
        if confirm and not self._confirm_clear(len(unpinned)):
            return 0
        removed = self._store.clear_unpinned()
        self.refresh()
        pinned = sum(1 for item in self._store.items() if item.get("pinned"))
        if pinned:
            self._status.set_text(
                f"Historial vaciado. Se conservaron {pinned} fijadas."
            )
        else:
            self._status.set_text("Historial vaciado.")
        return removed

    def _confirm_clear(self, count: int) -> bool:
        parent = self.get_toplevel()
        if not isinstance(parent, Gtk.Window):
            parent = None
        dialog = Gtk.MessageDialog(
            transient_for=parent,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            text="¿Vaciar el historial?",
        )
        extra = "entrada" if count == 1 else "entradas"
        dialog.format_secondary_text(
            f"Se borrarán {count} {extra} que no están fijadas. "
            "Las fijadas se quedan."
        )
        try:
            dialog.set_default_response(Gtk.ResponseType.CANCEL)
            response = dialog.run()
        finally:
            dialog.destroy()
        return response == Gtk.ResponseType.OK

    def _make_row(self, item: dict) -> Gtk.ListBoxRow:
        row = Gtk.ListBoxRow()
        row._item_id = item.get("id")
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.set_margin_start(6)
        box.set_margin_end(6)
        box.set_margin_top(4)
        box.set_margin_bottom(4)

        if item.get("kind") == "image":
            image = Gtk.Image()
            thumb = self._store.thumb_path(item)
            if thumb and os.path.exists(thumb):
                try:
                    pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                        thumb, CLIPBOARD_THUMB_SIZE, CLIPBOARD_THUMB_SIZE, True,
                    )
                    image.set_from_pixbuf(pixbuf)
                except Exception:
                    image.set_from_icon_name("image-x-generic", Gtk.IconSize.DND)
            else:
                image.set_from_icon_name("image-x-generic", Gtk.IconSize.DND)
            box.pack_start(image, False, False, 0)

        pin_mark = "📌 " if item.get("pinned") else ""
        label = Gtk.Label(label=pin_mark + (item.get("preview") or item.get("text") or ""))
        label.set_xalign(0)
        label.set_ellipsize(3)  # Pango.EllipsizeMode.END
        label.set_max_width_chars(32)
        box.pack_start(label, True, True, 0)

        kind = "imagen" if item.get("kind") == "image" else "texto"
        kind_label = Gtk.Label(label=kind)
        kind_label.get_style_context().add_class("dim-label")
        box.pack_end(kind_label, False, False, 0)

        item_id = item.get("id")
        row_delete = Gtk.Button(label="Borrar")
        row_delete.set_relief(Gtk.ReliefStyle.NONE)
        row_delete.set_tooltip_text("Borrar esta entrada")
        row_delete.connect("clicked", self._on_row_delete_clicked, item_id)
        box.pack_end(row_delete, False, False, 0)

        row.add(box)
        return row

    def _on_row_delete_clicked(self, _button, item_id):
        self.delete_item(item_id)

    def _update_status(self):
        total = len(self._store.items())
        pinned = sum(1 for item in self._store.items() if item.get("pinned"))
        shown = len(self._rows)
        query = self._entry.get_text().strip()
        base = f"{total} elementos · {pinned} fijados"
        if query:
            self._status.set_text(f"{shown} coincidencias · {base}")
        else:
            self._status.set_text(base + "  ·  Enter copia · Borrar quita la entrada")

    def _sync_pin_label(self):
        item_id = self.selected_id()
        item = self._store.get(item_id) if item_id else None
        if item and item.get("pinned"):
            self._pin_btn.set_label("Quitar pin")
        else:
            self._pin_btn.set_label("Fijar")

    def _sync_delete_actions(self):
        has_selection = self.selected_id() is not None
        has_unpinned = any(not item.get("pinned") for item in self._store.items())
        if hasattr(self, "_delete_btn"):
            self._delete_btn.set_sensitive(has_selection)
        if hasattr(self, "_clear_btn"):
            self._clear_btn.set_sensitive(has_unpinned)

    def _on_search_changed(self, *_args):
        if self._debounce_id is not None:
            GLib.source_remove(self._debounce_id)
        self._debounce_id = GLib.timeout_add(CLIPBOARD_SEARCH_DEBOUNCE_MS, self._flush_search)

    def _flush_search(self):
        self._debounce_id = None
        self.refresh()
        return False

    def _on_row_activated(self, _list, _row):
        self.copy_selected()

    def _on_row_selected(self, _list, _row):
        self._sync_pin_label()
        self._sync_delete_actions()
        self._sync_preview()

    def _sync_preview(self):
        item_id = self.selected_id()
        item = self._store.get(item_id) if item_id else None
        if not item or item.get("kind") != "image":
            self.hide_preview()
            return
        path = self._store.image_path(item)
        if not path or not os.path.exists(path):
            self.hide_preview()
            return
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 420, 280, True)
        except Exception:
            self.hide_preview()
            return
        self._preview.set_from_pixbuf(pixbuf)
        self._preview_frame.set_no_show_all(False)
        self._preview_frame.show_all()
        self._preview_frame.set_no_show_all(True)
        if not self._previewing_image:
            self._previewing_image = True
            if self._on_preview_changed:
                self._on_preview_changed(True)

    def _on_key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self.request_close()
            return True
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.copy_selected()
            return True
        if event.keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete):
            if _widget is self._entry:
                return False
            self.delete_selected()
            return True
        if event.keyval in (Gdk.KEY_Down, Gdk.KEY_KP_Down):
            self._move_selection(1)
            return True
        if event.keyval in (Gdk.KEY_Up, Gdk.KEY_KP_Up):
            self._move_selection(-1)
            return True
        return False

    def _move_selection(self, delta: int):
        row = self._list.get_selected_row()
        index = row.get_index() if row is not None else -1
        nxt = self._list.get_row_at_index(max(0, index + delta))
        if nxt is not None:
            self._list.select_row(nxt)
            self._sync_pin_label()
            self._sync_delete_actions()
            self._sync_preview()
            self._entry.grab_focus()


# Compatibility alias for older imports. The UI is a panel, not a window.
ClipboardHistoryWindow = ClipboardHistoryPanel


class ClipboardHistoryController:
    """Owns the store and the watcher. The list panel lives inside the widget."""

    def __init__(
        self,
        directory: Optional[str] = None,
        theme_apply: Optional[Callable] = None,
        limit: Optional[int] = None,
    ):
        kwargs = {}
        if limit is not None:
            kwargs["limit"] = limit
        self.store = ClipboardStore(directory or default_clipboard_dir(), **kwargs)
        self.store.load()
        self.watcher = ClipboardWatcher(self.store, on_changed=self._on_store_changed)
        self._theme_apply = theme_apply
        self._panel: Optional[ClipboardHistoryPanel] = None

    def bind_panel(self, panel: ClipboardHistoryPanel) -> None:
        self._panel = panel

    def start(self):
        self.watcher.start()

    def show(self):
        if self._theme_apply:
            self._theme_apply()
        panel = self.panel()
        if panel is not None:
            panel.present_history()

    def panel(self) -> Optional[ClipboardHistoryPanel]:
        return self._panel

    def window(self):
        """No separate history window. Kept so overlay callers stay safe."""
        return None

    def shutdown(self):
        self.watcher.stop()
        self._panel = None

    def _on_store_changed(self):
        if self._panel is not None and self._panel.get_visible():
            self._panel.refresh()
