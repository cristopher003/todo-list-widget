"""File-name index and search window. Uses isolated temp data only."""

import os
import tempfile
import threading
import time

import pytest

from todo_widget.constants import DATA_DIR, TASKS_FILE, NOTES_FILE, CONFIG_FILE
from todo_widget.file_index import (
    index_count,
    index_exists,
    rebuild_index,
    search_index,
    should_skip_dir,
)
from todo_widget.ipc import CommandServer, send_command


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


@pytest.fixture
def isolated_tree():
    snap = _snapshot_real_todo()
    tmp = tempfile.TemporaryDirectory(prefix="todo-file-search-")
    root = tmp.name
    os.makedirs(os.path.join(root, "docs"))
    os.makedirs(os.path.join(root, "node_modules", "pkg"))
    os.makedirs(os.path.join(root, ".git"))
    with open(os.path.join(root, "docs", "informe-anual.txt"), "w", encoding="utf-8") as fh:
        fh.write("contenido aislado")
    with open(os.path.join(root, "docs", "window-notes.md"), "w", encoding="utf-8") as fh:
        fh.write("notas")
    with open(os.path.join(root, "unico-archivo-busqueda.py"), "w", encoding="utf-8") as fh:
        fh.write("print('ok')")
    with open(os.path.join(root, "node_modules", "pkg", "hidden-lib.js"), "w", encoding="utf-8") as fh:
        fh.write("skip me")
    with open(os.path.join(root, ".git", "config"), "w", encoding="utf-8") as fh:
        fh.write("skip git")
    db_path = os.path.join(root, "index.sqlite")
    yield root, db_path
    tmp.cleanup()
    _assert_real_todo_untouched(snap)


def test_skip_hidden_and_vendor_dirs():
    assert should_skip_dir(".git")
    assert should_skip_dir("node_modules")
    assert should_skip_dir(".cache")
    assert not should_skip_dir("Documentos")


def test_rebuild_and_search_by_name_and_path(isolated_tree):
    root, db_path = isolated_tree
    count = rebuild_index(db_path, roots=[root])
    assert count >= 4
    assert index_exists(db_path)
    assert index_count(db_path) == count

    by_name = search_index(db_path, "unico-archivo-busqueda")
    names = [row[0] for row in by_name]
    assert "unico-archivo-busqueda.py" in names
    assert by_name[0][1].endswith("unico-archivo-busqueda.py")

    by_path = search_index(db_path, "docs/informe")
    paths = [row[1] for row in by_path]
    assert any(p.endswith(os.path.join("docs", "informe-anual.txt")) for p in paths)

    skipped = search_index(db_path, "hidden-lib")
    assert skipped == []
    skipped_git = search_index(db_path, "config")
    assert all(".git" not in row[1] for row in skipped_git)


def test_ranking_prefers_exact_filename(isolated_tree):
    root, db_path = isolated_tree
    extra = os.path.join(root, "docs", "unico-archivo-busqueda.py.bak")
    with open(extra, "w", encoding="utf-8") as fh:
        fh.write("bak")
    rebuild_index(db_path, roots=[root])
    results = search_index(db_path, "unico-archivo-busqueda.py")
    assert results
    assert results[0][0] == "unico-archivo-busqueda.py"


def test_query_runs_off_main_thread(isolated_tree):
    root, db_path = isolated_tree
    rebuild_index(db_path, roots=[root])
    box = {}

    def worker():
        box["thread"] = threading.current_thread().name
        box["results"] = search_index(db_path, "informe-anual")

    thread = threading.Thread(target=worker, name="query-worker")
    thread.start()
    thread.join(timeout=5)
    assert box["thread"] == "query-worker"
    assert any(row[0] == "informe-anual.txt" for row in box["results"])


def test_special_characters_do_not_crash(isolated_tree):
    root, db_path = isolated_tree
    rebuild_index(db_path, roots=[root])
    assert search_index(db_path, '"*()') == []
    assert search_index(db_path, "informe-anual")


def test_index_does_not_write_todo_json(isolated_tree):
    root, db_path = isolated_tree
    before = _snapshot_real_todo()
    rebuild_index(db_path, roots=[root])
    search_index(db_path, "window")
    assert os.path.abspath(db_path).startswith(os.path.abspath(root))
    assert DATA_DIR not in os.path.abspath(db_path)
    _assert_real_todo_untouched(before)


def test_ipc_roundtrip():
    tmp = tempfile.TemporaryDirectory(prefix="todo-ipc-")
    sock_path = os.path.join(tmp.name, "cmd.sock")
    seen = []
    server = CommandServer(sock_path, seen.append)
    # CommandServer dispatches with GLib.idle_add; drive a tiny default context.
    from gi.repository import GLib

    server.start()
    try:
        assert send_command(sock_path, "search")
        deadline = time.time() + 2
        ctx = GLib.MainContext.default()
        while time.time() < deadline and not seen:
            while ctx.pending():
                ctx.iteration(False)
            time.sleep(0.02)
        assert seen == ["search"]
    finally:
        server.stop()
        tmp.cleanup()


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


@pytest.mark.skipif(not _gtk_available(), reason="GTK/display no disponible")
def test_search_panel_lives_inside_host_and_finds_isolated_file(isolated_tree):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    from todo_widget.search_window import FileSearchPanel

    root, db_path = isolated_tree
    rebuild_index(db_path, roots=[root])

    host = Gtk.Window()
    host.set_title("todo-widget-search-host")
    host.set_default_size(480, 560)
    closed = {"value": False}
    panel = FileSearchPanel(
        db_path, roots=[root], on_close=lambda: closed.__setitem__("value", True),
    )
    host.add(panel)
    try:
        host.show_all()
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)

        assert panel.get_toplevel() is host
        assert not isinstance(panel, Gtk.Window)
        panel.set_query("unico-archivo-busqueda")
        deadline = time.time() + 3
        found = False
        while time.time() < deadline:
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)
            results = panel.visible_results()
            if any(row[0] == "unico-archivo-busqueda.py" for row in results):
                found = True
                break
            time.sleep(0.03)
        assert found, panel.visible_results()
        path = panel.selected_path()
        assert path and path.endswith("unico-archivo-busqueda.py")
        assert root in path
        panel.request_close()
        assert closed["value"] is True
    finally:
        host.destroy()
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
