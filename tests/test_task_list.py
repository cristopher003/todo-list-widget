"""6.3 + 6.4 Integration tests for TaskListView rebuild modes and selection."""

import os
import tempfile
from datetime import date, timedelta

import pytest

# GTK integration tests require a display — skip gracefully if none
gi = pytest.importorskip("gi")
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from todo_widget.models import Task
from todo_widget.persistence import TaskStore
from todo_widget.themes import THEMES
from todo_widget.constants import TODAY_FOLDER, DEFAULT_FOLDER


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------

class _FakeThemeManager:
    @property
    def current(self):
        return THEMES["dracula"]


@pytest.fixture
def temp_store():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        path = f.name
    store = TaskStore(path)
    yield store
    if os.path.exists(path):
        os.remove(path)


def _make_list_view(store):
    from todo_widget.components.task_list import TaskListView
    view = TaskListView(
        store,
        _FakeThemeManager(),
        on_toggle=lambda i, v: None,
        on_edit=lambda: None,
        on_context_menu=lambda e, i: None,
    )
    return view


def _row_indices(view):
    """Return the list of real_index values from visible rows."""
    lb = view._listbox
    return [getattr(row, "real_index", None) for row in lb.get_children()]


# ---------------------------------------------------------------------------
# 6.3 — rebuild modes
# ---------------------------------------------------------------------------

def test_rebuild_normal_folder_shows_only_matching_tasks(temp_store):
    """rebuild in normal mode shows only tasks for the given folder."""
    temp_store.add(Task(text="Work task", folder="Work"))
    temp_store.add(Task(text="Home task", folder="Home"))
    temp_store.add(Task(text="Another work", folder="Work"))

    view = _make_list_view(temp_store)
    view.rebuild("Work", "all")

    indices = _row_indices(view)
    assert len(indices) == 2
    tasks = temp_store.tasks
    for idx in indices:
        assert tasks[idx].folder == "Work"


def test_rebuild_today_mode_shows_due_and_overdue(temp_store):
    """rebuild in TODAY mode shows tasks due today and overdue, cross-folder."""
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    temp_store.add(Task(text="Due today", folder="Work", due=today))
    temp_store.add(Task(text="Overdue", folder="Home", due=yesterday))
    temp_store.add(Task(text="Future task", folder="Work", due=tomorrow))
    temp_store.add(Task(text="No due", folder="Work"))

    view = _make_list_view(temp_store)
    view.rebuild(TODAY_FOLDER, "all")

    indices = _row_indices(view)
    assert len(indices) == 2
    tasks = temp_store.tasks
    texts = {tasks[i].text for i in indices}
    assert "Due today" in texts
    assert "Overdue" in texts


def test_rebuild_with_search_query_filters_by_text(temp_store):
    """rebuild with search_query filters tasks by text substring."""
    temp_store.add(Task(text="Buy milk", folder=DEFAULT_FOLDER))
    temp_store.add(Task(text="Study Python", folder=DEFAULT_FOLDER))
    temp_store.add(Task(text="Buy eggs", folder=DEFAULT_FOLDER))

    view = _make_list_view(temp_store)
    view.rebuild(DEFAULT_FOLDER, "all", search_query="buy")

    indices = _row_indices(view)
    assert len(indices) == 2
    tasks = temp_store.tasks
    texts = {tasks[i].text for i in indices}
    assert "Buy milk" in texts
    assert "Buy eggs" in texts


def test_rebuild_with_search_query_matches_short_detail(temp_store):
    """rebuild search also matches the short task detail (Task.notes)."""
    temp_store.add(Task(text="Call", folder=DEFAULT_FOLDER, notes="ask about invoice"))
    temp_store.add(Task(text="Write", folder=DEFAULT_FOLDER, notes=""))

    view = _make_list_view(temp_store)
    view.rebuild(DEFAULT_FOLDER, "all", search_query="invoice")

    indices = _row_indices(view)
    assert len(indices) == 1
    assert temp_store.tasks[indices[0]].text == "Call"


def test_rebuild_today_with_search_query_composes(temp_store):
    """rebuild TODAY + search_query shows only today tasks matching query."""
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    temp_store.add(Task(text="Buy milk", folder="Work", due=today))
    temp_store.add(Task(text="Buy eggs", folder="Home", due=yesterday))
    temp_store.add(Task(text="Study Python", folder="Work", due=today))

    view = _make_list_view(temp_store)
    view.rebuild(TODAY_FOLDER, "all", search_query="buy")

    indices = _row_indices(view)
    assert len(indices) == 2
    tasks = temp_store.tasks
    texts = {tasks[i].text for i in indices}
    assert "Buy milk" in texts
    assert "Buy eggs" in texts
    assert "Study Python" not in texts


def test_rebuild_row_real_index_is_correct(temp_store):
    """Each displayed row.real_index correctly maps to the task in the store."""
    temp_store.add(Task(text="Task A", folder=DEFAULT_FOLDER))
    temp_store.add(Task(text="Task B", folder="Other"))
    temp_store.add(Task(text="Task C", folder=DEFAULT_FOLDER))

    view = _make_list_view(temp_store)
    view.rebuild(DEFAULT_FOLDER, "all")

    tasks = temp_store.tasks
    for row in view._listbox.get_children():
        idx = row.real_index
        assert tasks[idx].folder == DEFAULT_FOLDER


# ---------------------------------------------------------------------------
# 6.4 — get_selected_index
# ---------------------------------------------------------------------------

def test_get_selected_index_returns_none_when_no_selection(temp_store):
    """get_selected_index returns None when no row is selected."""
    temp_store.add(Task(text="Task A", folder=DEFAULT_FOLDER))
    view = _make_list_view(temp_store)
    view.rebuild(DEFAULT_FOLDER, "all")

    assert view.get_selected_index() is None


def test_get_selected_index_returns_real_index_after_selection(temp_store):
    """get_selected_index returns the real_index of the selected row."""
    temp_store.add(Task(text="Task A", folder=DEFAULT_FOLDER))
    temp_store.add(Task(text="Task B", folder="Other"))
    temp_store.add(Task(text="Task C", folder=DEFAULT_FOLDER))

    view = _make_list_view(temp_store)
    view.rebuild(DEFAULT_FOLDER, "all")

    rows = view._listbox.get_children()
    assert len(rows) == 2  # Task A (idx=0) and Task C (idx=2)

    # Select the second row (Task C at real_index=2)
    view._listbox.select_row(rows[1])
    selected = view.get_selected_index()
    assert selected == 2  # real_index of "Task C"
