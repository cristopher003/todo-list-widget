"""Tests for the first optimization pass: Today clear, corrupt JSON, search, close."""

import json
import os
import tempfile
from datetime import date, timedelta

import pytest

from todo_widget.constants import DEFAULT_FOLDER, TODAY_FOLDER
from todo_widget.models import Task, Note
from todo_widget.persistence import TaskStore, NoteStore, ConfigStore


def _cleanup(path):
    for suffix in ("", ".tmp", ".bak"):
        p = path + suffix if suffix else path
        if os.path.exists(p):
            os.remove(p)


@pytest.fixture
def temp_tasks_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        path = f.name
    yield path
    _cleanup(path)


@pytest.fixture
def temp_notes_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        path = f.name
    yield path
    _cleanup(path)


def test_remove_completed_in_today_view(temp_tasks_file):
    """Clear completed in Today removes done today/overdue tasks, keeps others."""
    store = TaskStore(temp_tasks_file)
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    store.add(Task(text="Hoy hecha", folder="Work", due=today, done=True))
    store.add(Task(text="Vencida hecha", folder="Home", due=yesterday, done=True))
    store.add(Task(text="Hoy pendiente", folder="Work", due=today, done=False))
    store.add(Task(text="Futura hecha", folder="Work", due=tomorrow, done=True))
    store.add(Task(text="Sin fecha hecha", folder=DEFAULT_FOLDER, done=True))

    store.remove_completed(TODAY_FOLDER)

    texts = {t.text for t in store.tasks}
    assert "Hoy hecha" not in texts
    assert "Vencida hecha" not in texts
    assert "Hoy pendiente" in texts
    assert "Futura hecha" in texts
    assert "Sin fecha hecha" in texts


def test_remove_completed_folder_still_scoped(temp_tasks_file):
    store = TaskStore(temp_tasks_file)
    store.add(Task(text="A", folder="Work", done=True))
    store.add(Task(text="B", folder="Home", done=True))
    store.remove_completed("Work")
    texts = {t.text for t in store.tasks}
    assert texts == {"B"}


def test_search_tasks_includes_short_detail(temp_tasks_file):
    store = TaskStore(temp_tasks_file)
    store.add(Task(text="Reunión", notes="preparar slides del cliente"))
    store.add(Task(text="Otra", notes="nada"))
    results = store.search_tasks("slides")
    assert len(results) == 1
    assert results[0][1].text == "Reunión"


def test_corrupt_tasks_json_keeps_file_and_blocks_overwrite(temp_tasks_file):
    corrupt = "{esto no es json"
    with open(temp_tasks_file, "w", encoding="utf-8") as f:
        f.write(corrupt)

    store = TaskStore(temp_tasks_file)
    assert store.tasks == []
    assert store.save_blocked is True
    assert store.load_error

    with open(temp_tasks_file, "r", encoding="utf-8") as f:
        assert f.read() == corrupt
    assert os.path.exists(temp_tasks_file + ".bak")
    with open(temp_tasks_file + ".bak", "r", encoding="utf-8") as f:
        assert f.read() == corrupt

    store.add(Task(text="No debe pisar"))
    with open(temp_tasks_file, "r", encoding="utf-8") as f:
        assert f.read() == corrupt


def test_corrupt_notes_json_keeps_file_and_blocks_overwrite(temp_notes_file):
    corrupt = "[{]"
    with open(temp_notes_file, "w", encoding="utf-8") as f:
        f.write(corrupt)

    store = NoteStore(temp_notes_file)
    assert store.notes == []
    assert store.save_blocked is True

    with open(temp_notes_file, "r", encoding="utf-8") as f:
        assert f.read() == corrupt
    assert os.path.exists(temp_notes_file + ".bak")

    store.add(Note(title="No debe pisar"))
    with open(temp_notes_file, "r", encoding="utf-8") as f:
        assert f.read() == corrupt


def test_empty_json_file_is_not_treated_as_corrupt(temp_tasks_file):
    store = TaskStore(temp_tasks_file)
    assert store.tasks == []
    assert store.save_blocked is False
    store.add(Task(text="ok"))
    store2 = TaskStore(temp_tasks_file)
    assert len(store2.tasks) == 1


def test_malformed_task_item_does_not_overwrite(temp_tasks_file):
    payload = [{"done": False}]  # missing required text
    with open(temp_tasks_file, "w", encoding="utf-8") as f:
        json.dump(payload, f)

    store = TaskStore(temp_tasks_file)
    assert store.tasks == []
    assert store.save_blocked is True
    store.save()
    with open(temp_tasks_file, "r", encoding="utf-8") as f:
        loaded = json.load(f)
    assert loaded == payload


def test_legacy_notes_gain_stable_ids(temp_notes_file):
    with open(temp_notes_file, "w", encoding="utf-8") as f:
        json.dump([{"title": "Vieja", "content": "x"}], f)
    store = NoteStore(temp_notes_file)
    assert store.notes[0].id
    store2 = NoteStore(temp_notes_file)
    assert store2.notes[0].id == store.notes[0].id


def test_task_save_is_compact_json(temp_tasks_file):
    store = TaskStore(temp_tasks_file)
    store.add(Task(text="Compacta"))
    with open(temp_tasks_file, "r", encoding="utf-8") as f:
        raw = f.read()
    assert "\n" not in raw.strip()
    assert json.loads(raw)[0]["text"] == "Compacta"


def _gtk_available():
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk
        return Gdk.Display.get_default() is not None
    except Exception:
        return False


@pytest.mark.skipif(not _gtk_available(), reason="GTK display required")
def test_close_quits_and_minimize_hides(monkeypatch, tmp_path):
    gi = pytest.importorskip("gi")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    from todo_widget.persistence import ConfigStore as CS, TaskStore as TS
    from todo_widget.themes import ThemeManager
    from todo_widget import window as window_mod

    notes_path = str(tmp_path / "notes.json")
    monkeypatch.setattr(window_mod, "NOTES_FILE", notes_path)

    config = CS(str(tmp_path / "config.json"))
    tasks = TS(str(tmp_path / "tasks.json"))
    theme = ThemeManager(config)

    minimized = []
    widget = window_mod.TodoWidget(
        config, tasks, theme, on_minimize=lambda: minimized.append(True)
    )
    widget._notif_scheduler.stop()

    quit_calls = []
    monkeypatch.setattr(Gtk, "main_quit", lambda: quit_calls.append(True))

    widget._on_minimize_clicked()
    assert minimized == [True]
    assert quit_calls == []

    widget._on_close()
    assert quit_calls == [True]
    widget.destroy()


@pytest.mark.skipif(not _gtk_available(), reason="GTK display required")
def test_search_rebuilds_list_not_via_full_refresh_helper(tmp_path, monkeypatch):
    """Debounced search applies the list filter, including short detail."""
    gi = pytest.importorskip("gi")
    gi.require_version("Gtk", "3.0")

    from todo_widget.themes import ThemeManager
    from todo_widget import window as window_mod
    from todo_widget.constants import DEFAULT_FOLDER as DF

    monkeypatch.setattr(window_mod, "NOTES_FILE", str(tmp_path / "notes.json"))
    config = ConfigStore(str(tmp_path / "config.json"))
    tasks = TaskStore(str(tmp_path / "tasks.json"))
    tasks.add(Task(text="Alpha", folder=DF, notes="detalle oculto"))
    tasks.add(Task(text="Beta", folder=DF, notes=""))
    tasks.add(Task(text="Gamma", folder="Otra", notes="detalle oculto"))
    theme = ThemeManager(config)
    widget = window_mod.TodoWidget(config, tasks, theme)
    widget._notif_scheduler.stop()

    widget._search_query = "oculto"
    widget._apply_search()
    rows = widget._task_list._listbox.get_children()
    texts = {tasks.tasks[row.real_index].text for row in rows}
    # Folder-scoped: Gamma is in another folder and must not appear.
    assert texts == {"Alpha"}
    widget.destroy()
