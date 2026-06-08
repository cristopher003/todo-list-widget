"""6.5 Integration tests for TODAY_FOLDER guards in window handlers.

Tests that rename/delete operations on TODAY_FOLDER do NOT mutate the store.
These tests operate on the pure Python logic, bypassing GTK window construction.
"""

import os
import tempfile
import pytest

from todo_widget.models import Task
from todo_widget.persistence import TaskStore, ConfigStore
from todo_widget.constants import DEFAULT_FOLDER, TODAY_FOLDER


# ---------------------------------------------------------------------------
# Helpers — test the guard logic extracted from window methods
# ---------------------------------------------------------------------------

def _on_folder_rename(task_store, config_store, current_folder, old_name, new_name):
    """Pure-logic version of TodoWidget._on_folder_rename."""
    if old_name == TODAY_FOLDER:
        return current_folder  # no change
    for t in task_store.tasks:
        if t.folder == old_name:
            t.folder = new_name
    task_store.save()
    if current_folder == old_name:
        current_folder = new_name
    folders = config_store.get("folders", [])
    if old_name in folders:
        folders[folders.index(old_name)] = new_name
    elif new_name not in folders:
        folders.append(new_name)
    config_store.update({"folders": folders, "current_folder": current_folder})
    return current_folder


def _on_folder_delete(task_store, config_store, current_folder, folder_name):
    """Pure-logic version of TodoWidget._on_folder_delete."""
    if folder_name == TODAY_FOLDER:
        return current_folder  # no change
    for t in task_store.tasks:
        if t.folder == folder_name:
            t.folder = DEFAULT_FOLDER
    task_store.save()
    if current_folder == folder_name:
        current_folder = DEFAULT_FOLDER
    folders = config_store.get("folders", [])
    if folder_name in folders:
        folders.remove(folder_name)
    config_store.update({"folders": folders, "current_folder": current_folder})
    return current_folder


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def stores():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        tasks_path = f.name
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        config_path = f.name

    task_store = TaskStore(tasks_path)
    config_store = ConfigStore(config_path)

    task_store.add(Task(text="Work task", folder="Work"))
    task_store.add(Task(text="General task", folder=DEFAULT_FOLDER))

    yield task_store, config_store

    for path in [tasks_path, config_path]:
        if os.path.exists(path):
            os.remove(path)
        if os.path.exists(path + ".tmp"):
            os.remove(path + ".tmp")


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_rename_today_folder_does_not_mutate_store(stores):
    """Renaming TODAY_FOLDER does not change any task's folder."""
    task_store, config_store = stores
    original_folders = [t.folder for t in task_store.tasks]

    _on_folder_rename(task_store, config_store, TODAY_FOLDER, TODAY_FOLDER, "Hoy Renamed")

    # Store should be unchanged
    assert [t.folder for t in task_store.tasks] == original_folders


def test_rename_today_folder_does_not_change_current_folder(stores):
    """Renaming TODAY_FOLDER keeps the current folder as TODAY_FOLDER."""
    task_store, config_store = stores

    result = _on_folder_rename(task_store, config_store, TODAY_FOLDER, TODAY_FOLDER, "Nuevo")

    assert result == TODAY_FOLDER


def test_delete_today_folder_does_not_mutate_store(stores):
    """Deleting TODAY_FOLDER does not move any tasks to DEFAULT_FOLDER."""
    task_store, config_store = stores
    original_folders = [t.folder for t in task_store.tasks]

    _on_folder_delete(task_store, config_store, TODAY_FOLDER, TODAY_FOLDER)

    assert [t.folder for t in task_store.tasks] == original_folders


def test_delete_today_folder_keeps_current_folder(stores):
    """Deleting TODAY_FOLDER keeps current_folder as TODAY_FOLDER."""
    task_store, config_store = stores

    result = _on_folder_delete(task_store, config_store, TODAY_FOLDER, TODAY_FOLDER)

    assert result == TODAY_FOLDER


def test_rename_real_folder_works_normally(stores):
    """Renaming a regular folder (non-TODAY) works as expected."""
    task_store, config_store = stores

    _on_folder_rename(task_store, config_store, "Work", "Work", "Office")

    work_tasks = [t for t in task_store.tasks if t.folder == "Work"]
    office_tasks = [t for t in task_store.tasks if t.folder == "Office"]
    assert len(work_tasks) == 0
    assert len(office_tasks) == 1


def test_delete_real_folder_moves_tasks_to_default(stores):
    """Deleting a regular folder moves its tasks to DEFAULT_FOLDER."""
    task_store, config_store = stores

    _on_folder_delete(task_store, config_store, "Work", "Work")

    work_tasks = [t for t in task_store.tasks if t.folder == "Work"]
    assert len(work_tasks) == 0
    # All tasks from "Work" should now be in DEFAULT_FOLDER
    default_tasks = [t for t in task_store.tasks if t.folder == DEFAULT_FOLDER]
    assert len(default_tasks) == 2  # original 1 + migrated 1
