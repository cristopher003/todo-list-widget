"""6.1 Unit tests for TaskStore.search_tasks."""

import os
import tempfile
import pytest
from todo_widget.models import Task
from todo_widget.persistence import TaskStore
from todo_widget.constants import DEFAULT_FOLDER


@pytest.fixture
def temp_tasks_file():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        temp_path = f.name
    yield temp_path
    if os.path.exists(temp_path):
        os.remove(temp_path)
    if os.path.exists(temp_path + ".tmp"):
        os.remove(temp_path + ".tmp")


@pytest.fixture
def task_store(temp_tasks_file):
    return TaskStore(temp_tasks_file)


@pytest.fixture
def populated_store(task_store):
    task_store.add(Task(text="Comprar leche", folder=DEFAULT_FOLDER))
    task_store.add(Task(text="Estudiar Python", folder=DEFAULT_FOLDER))
    task_store.add(Task(text="Llamar al médico", folder="Salud"))
    task_store.add(Task(text="Revisar Python docs", folder="Trabajo"))
    return task_store


def test_search_tasks_empty_query_returns_all(populated_store):
    """search_tasks('') returns all tasks with their indices."""
    results = populated_store.search_tasks("")
    assert len(results) == 4
    # Each result is a (int, Task) tuple
    for idx, task in results:
        assert isinstance(idx, int)
        assert isinstance(task, Task)


def test_search_tasks_none_query_returns_all(populated_store):
    """search_tasks(None) returns all tasks (treated as empty query)."""
    results = populated_store.search_tasks(None)
    assert len(results) == 4


def test_search_tasks_partial_match(populated_store):
    """search_tasks returns tasks whose text contains the substring."""
    results = populated_store.search_tasks("leche")
    assert len(results) == 1
    assert results[0][1].text == "Comprar leche"


def test_search_tasks_case_insensitive(populated_store):
    """search_tasks is case-insensitive."""
    results_lower = populated_store.search_tasks("python")
    results_upper = populated_store.search_tasks("PYTHON")
    results_mixed = populated_store.search_tasks("Python")
    assert len(results_lower) == 2
    assert len(results_upper) == 2
    assert len(results_mixed) == 2


def test_search_tasks_no_match_returns_empty(populated_store):
    """search_tasks returns empty list when no tasks match."""
    results = populated_store.search_tasks("xyzzy_no_match")
    assert results == []


def test_search_tasks_preserves_real_indices(populated_store):
    """search_tasks returns original task indices, not renumbered."""
    results = populated_store.search_tasks("python")
    indices = [idx for idx, _ in results]
    # Task "Estudiar Python" is at index 1, "Revisar Python docs" at index 3
    assert 1 in indices
    assert 3 in indices


def test_search_tasks_cross_folder(populated_store):
    """search_tasks finds matches across all folders."""
    results = populated_store.search_tasks("python")
    folders = {task.folder for _, task in results}
    assert len(folders) == 2  # DEFAULT_FOLDER and "Trabajo"
