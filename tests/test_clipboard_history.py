"""Clipboard history store, watcher, and window. Isolated data only."""

import os
import stat
import subprocess
import tempfile
import time

import pytest

from todo_widget.clipboard_store import DIR_MODE, FILE_MODE, ClipboardStore
from todo_widget.constants import (
    CLIPBOARD_HOTKEY_LABEL,
    CONFIG_FILE,
    FILE_SEARCH_HOTKEY_LABEL,
    NOTES_FILE,
    SCREENSHOT_HOTKEY_LABEL,
    TASKS_FILE,
)

REAL_TODO_FILES = (TASKS_FILE, NOTES_FILE, CONFIG_FILE)


def _snapshot_real_todo():
    snap = {}
    for path in REAL_TODO_FILES:
        if os.path.exists(path):
            with open(path, "rb") as fh:
                snap[path] = fh.read()
        else:
            snap[path] = None
    return snap


def _assert_real_todo_untouched(snap):
    for path, before in snap.items():
        if before is None:
            assert not os.path.exists(path)
            continue
        with open(path, "rb") as fh:
            assert fh.read() == before


def _mode(path):
    return stat.S_IMODE(os.stat(path).st_mode)


def _save_system_clipboard():
    try:
        result = subprocess.run(
            ["xsel", "--clipboard", "--output"],
            capture_output=True,
            timeout=2,
        )
        return result.stdout
    except Exception:
        return None


def _restore_system_clipboard(payload):
    if payload is None:
        return
    try:
        subprocess.run(
            ["xsel", "--clipboard", "--input"],
            input=payload,
            timeout=2,
            check=False,
        )
    except Exception:
        pass


@pytest.fixture
def isolated_store():
    snap = _snapshot_real_todo()
    tmp = tempfile.TemporaryDirectory(prefix="todo-clipboard-")
    store = ClipboardStore(tmp.name, limit=3)
    store.load()
    yield store
    tmp.cleanup()
    _assert_real_todo_untouched(snap)


@pytest.fixture
def preserve_clipboard():
    before = _save_system_clipboard()
    yield
    _restore_system_clipboard(before)


def _gtk_available():
    if not os.environ.get("DISPLAY"):
        return False
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        Gtk.init_check()
        return True
    except Exception:
        return False


def _pump(seconds=0.8):
    from gi.repository import GLib, Gtk
    deadline = time.time() + seconds
    ctx = GLib.MainContext.default()
    while time.time() < deadline:
        while ctx.pending():
            ctx.iteration(False)
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(0.02)


def test_hotkey_does_not_reuse_existing_combos():
    assert CLIPBOARD_HOTKEY_LABEL == "Ctrl+Alt+V"
    assert CLIPBOARD_HOTKEY_LABEL != FILE_SEARCH_HOTKEY_LABEL
    assert CLIPBOARD_HOTKEY_LABEL != SCREENSHOT_HOTKEY_LABEL
    assert FILE_SEARCH_HOTKEY_LABEL == "Ctrl+Alt+Espacio"
    assert SCREENSHOT_HOTKEY_LABEL == "Ctrl+Alt+S"


def test_text_search_pin_and_limit(isolated_store):
    store = isolated_store
    first = store.add_text("alpha uno")
    store.add_text("beta dos")
    store.add_text("gamma tres")
    store.add_text("delta cuatro")
    texts = [item["text"] for item in store.items()]
    assert "alpha uno" not in texts
    assert texts[0] == "delta cuatro"
    assert len(store.items()) == 3

    pinned = store.add_text("fijado especial")
    store.set_pinned(pinned["id"], True)
    store.add_text("nuevo a")
    store.add_text("nuevo b")
    store.add_text("nuevo c")
    remaining = store.items()
    assert any(item["id"] == pinned["id"] and item["pinned"] for item in remaining)
    unpinned = [item for item in remaining if not item["pinned"]]
    assert len(unpinned) == 3

    hits = store.search("especial")
    assert len(hits) == 1
    assert hits[0]["id"] == pinned["id"]
    assert store.search("nuevo b")[0]["text"] == "nuevo b"
    assert first["kind"] == "text"


def test_history_permissions_and_separate_from_notes(isolated_store):
    store = isolated_store
    notes_before = None
    if os.path.exists(NOTES_FILE):
        with open(NOTES_FILE, "rb") as fh:
            notes_before = fh.read()
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00"
        b"\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x00\x03\x00\x01"
        b"\x00\x05\xfe\xd4\xef\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    item = store.add_image_png(png, 1, 1, thumb_png=png)
    store.add_text("solo texto")

    assert _mode(store.directory) == DIR_MODE
    assert _mode(store.images_dir) == DIR_MODE
    assert _mode(store.thumbs_dir) == DIR_MODE
    assert _mode(store.meta_path) == FILE_MODE
    image_path = store.image_path(item)
    assert image_path and os.path.exists(image_path)
    assert _mode(image_path) == FILE_MODE
    with open(store.meta_path, "rb") as fh:
        raw = fh.read()
    assert b"\x89PNG" not in raw
    assert b"notes.json" not in raw
    if notes_before is None:
        assert not os.path.exists(NOTES_FILE)
    else:
        with open(NOTES_FILE, "rb") as fh:
            assert fh.read() == notes_before
    assert os.path.abspath(store.directory) != os.path.abspath(os.path.dirname(TASKS_FILE))
    assert not os.path.abspath(store.meta_path).endswith("tasks.json")
    assert not os.path.abspath(store.meta_path).endswith("notes.json")


def test_copy_payload_text_and_image(isolated_store):
    store = isolated_store
    text_item = store.add_text("pegar esto")
    assert store.payload(text_item["id"]) == ("text", "pegar esto")
    png = b"\x89PNG\r\n\x1a\nfake"
    image_item = store.add_image_png(png, 8, 4)
    kind, path = store.payload(image_item["id"])
    assert kind == "image"
    with open(path, "rb") as fh:
        assert fh.read() == png


def test_duplicate_text_does_not_grow(isolated_store):
    store = isolated_store
    store.add_text("mismo")
    store.add_text("mismo", bump=False)
    assert len(store.items()) == 1


@pytest.mark.skipif(not _gtk_available(), reason="GTK/display no disponible")
def test_image_save_runs_off_gtk_thread(isolated_store, preserve_clipboard):
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, Gtk
    from todo_widget.clipboard_history import ClipboardWatcher

    Gtk.init_check()
    watcher = ClipboardWatcher(isolated_store)
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 12, 10)
    pixbuf.fill(0x336699FF)
    watcher.ingest_pixbuf(pixbuf)
    deadline = time.time() + 3
    while time.time() < deadline and watcher.last_image_save_thread is None:
        _pump(0.05)
    items = isolated_store.items()
    assert items, watcher.last_error
    assert items[0]["kind"] == "image"
    assert watcher.last_image_save_thread == "todo-clipboard"
    assert watcher.last_image_save_thread != "MainThread"
    image_path = isolated_store.image_path(items[0])
    assert os.path.exists(image_path)
    assert _mode(image_path) == FILE_MODE


@pytest.mark.skipif(not _gtk_available(), reason="GTK/display no disponible")
def test_watcher_records_text_while_widget_hidden(isolated_store, preserve_clipboard):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gtk
    from todo_widget.clipboard_history import ClipboardWatcher

    Gtk.init_check()
    hidden = Gtk.Window()
    hidden.set_title("TODO Widget")
    hidden.show_all()
    _pump(0.2)
    hidden.hide()
    assert hidden.get_visible() is False

    watcher = ClipboardWatcher(isolated_store)
    watcher.start()
    token = f"clipboard-hidden-{time.time()}"
    clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    clipboard.set_text(token, -1)
    clipboard.store()
    deadline = time.time() + 3
    found = False
    while time.time() < deadline:
        _pump(0.05)
        watcher.capture_now()
        _pump(0.1)
        if any(item.get("text") == token for item in isolated_store.items()):
            found = True
            break
    watcher.stop()
    hidden.destroy()
    assert found, isolated_store.items()


@pytest.mark.skipif(not _gtk_available(), reason="GTK/display no disponible")
def test_copy_text_back_to_clipboard(isolated_store, preserve_clipboard):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, Gtk
    from todo_widget.clipboard_history import ClipboardHistoryController

    Gtk.init_check()
    controller = ClipboardHistoryController(isolated_store.directory)
    controller.start()
    item = controller.store.add_text("volver-a-copiar")
    box = {}

    def done(ok, error):
        box["ok"] = ok
        box["error"] = error

    controller.watcher.copy_item(item["id"], on_done=done)
    deadline = time.time() + 2
    while time.time() < deadline and "ok" not in box:
        _pump(0.05)
    clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    text = clipboard.wait_for_text()
    controller.shutdown()
    assert box.get("ok") is True, box
    assert text == "volver-a-copiar"


@pytest.mark.skipif(not _gtk_available(), reason="GTK/display no disponible")
def test_history_panel_lives_inside_host_and_searchable(isolated_store):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    from todo_widget.clipboard_history import ClipboardHistoryPanel, ClipboardWatcher

    isolated_store.add_text("buscar-clip-unico")
    isolated_store.add_text("otro valor")
    watcher = ClipboardWatcher(isolated_store)
    host = Gtk.Window()
    host.set_title("todo-widget-clipboard-host")
    host.set_default_size(400, 540)
    closed = {"value": False}
    panel = ClipboardHistoryPanel(
        isolated_store, watcher, on_close=lambda: closed.__setitem__("value", True),
    )
    host.add(panel)
    try:
        assert not isinstance(panel, Gtk.Window)
        host.show_all()
        panel.set_query("buscar-clip-unico")
        panel.refresh()
        visible = panel.visible_items()
        assert len(visible) == 1
        assert visible[0]["text"] == "buscar-clip-unico"
        assert panel.get_toplevel() is host
        panel.copy_selected()
        _pump(0.2)
        panel.request_close()
        assert closed["value"] is True
    finally:
        host.destroy()
        _pump(0.1)


def _png_1x1():
    return (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00"
        b"\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x00\x03\x00\x01"
        b"\x00\x05\xfe\xd4\xef\x00\x00\x00\x00IEND\xaeB`\x82"
    )


def _button_labels(widget):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    found = []
    if isinstance(widget, Gtk.Button):
        label = widget.get_label()
        if label:
            found.append(label)
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            found.extend(_button_labels(child))
    return found


def test_remove_deletes_saved_image_and_thumb(isolated_store):
    store = isolated_store
    png = _png_1x1()
    item = store.add_image_png(png, 1, 1, thumb_png=png)
    image_path = store.image_path(item)
    thumb_path = store.thumb_path(item)
    assert image_path and os.path.exists(image_path)
    assert thumb_path and os.path.exists(thumb_path)
    assert store.remove(item["id"]) is True
    assert store.get(item["id"]) is None
    assert not os.path.exists(image_path)
    assert not os.path.exists(thumb_path)
    store.load()
    assert store.items() == []


def test_clear_unpinned_keeps_pinned_and_their_files(isolated_store):
    store = isolated_store
    png = _png_1x1()
    pinned_image = store.add_image_png(png, 1, 1, thumb_png=png)
    store.set_pinned(pinned_image["id"], True)
    pinned_text = store.add_text("fijado-para-conservar")
    store.set_pinned(pinned_text["id"], True)
    loose_text = store.add_text("suelto-para-borrar")
    other_png = png + b"\x00"
    loose_image = store.add_image_png(other_png, 1, 1, thumb_png=png)

    pinned_image_path = store.image_path(store.get(pinned_image["id"]))
    pinned_thumb_path = store.thumb_path(store.get(pinned_image["id"]))
    loose_image_path = store.image_path(loose_image)
    loose_thumb_path = store.thumb_path(loose_image)
    assert os.path.exists(pinned_image_path)
    assert os.path.exists(loose_image_path)

    removed = store.clear_unpinned()
    assert removed == 2
    remaining_ids = {item["id"] for item in store.items()}
    assert remaining_ids == {pinned_image["id"], pinned_text["id"]}
    assert all(item["pinned"] for item in store.items())
    assert store.get(loose_text["id"]) is None
    assert store.get(loose_image["id"]) is None
    assert os.path.exists(pinned_image_path)
    assert os.path.exists(pinned_thumb_path)
    assert not os.path.exists(loose_image_path)
    assert not os.path.exists(loose_thumb_path)

    assert store.remove(pinned_text["id"]) is True
    assert store.get(pinned_text["id"]) is None
    assert store.get(pinned_image["id"]) is not None


@pytest.mark.skipif(not _gtk_available(), reason="GTK/display no disponible")
def test_history_panel_can_delete_one_entry_and_clear_unpinned(isolated_store):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    from todo_widget.clipboard_history import ClipboardHistoryPanel, ClipboardWatcher

    keep = isolated_store.add_text("conservar-fijado")
    isolated_store.set_pinned(keep["id"], True)
    drop = isolated_store.add_text("borrar-esta-entrada")
    isolated_store.add_text("tambien-suelta")
    watcher = ClipboardWatcher(isolated_store)
    host = Gtk.Window()
    host.set_title("todo-widget-clipboard-delete-host")
    host.set_default_size(400, 540)
    panel = ClipboardHistoryPanel(isolated_store, watcher)
    host.add(panel)
    try:
        host.show_all()
        panel.present_history()
        _pump(0.2)
        labels = _button_labels(panel)
        assert "Borrar" in labels
        assert "Vaciar historial" in labels

        panel.set_query("borrar-esta-entrada")
        panel.refresh()
        _pump(0.1)
        assert len(panel.visible_items()) == 1
        panel.delete_selected()
        _pump(0.1)
        assert isolated_store.get(drop["id"]) is None
        assert isolated_store.get(keep["id"]) is not None

        panel.set_query("")
        panel.refresh()
        removed = panel.clear_history(confirm=False)
        _pump(0.1)
        assert removed == 1
        remaining = isolated_store.items()
        assert len(remaining) == 1
        assert remaining[0]["id"] == keep["id"]
        assert remaining[0]["pinned"] is True
        assert "Borrar" in _button_labels(panel)
    finally:
        host.destroy()
        _pump(0.1)
