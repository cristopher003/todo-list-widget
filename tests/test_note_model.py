"""4.1 Unit tests for Note model."""

import pytest
from datetime import datetime
from todo_widget.models import Note
from todo_widget.constants import DEFAULT_FOLDER


def test_create_note_with_title_and_content():
    """Note can be created with title and content."""
    note = Note(title="Mi nota", content="Contenido de prueba")
    assert note.title == "Mi nota"
    assert note.content == "Contenido de prueba"


def test_note_default_folder():
    """Note defaults to DEFAULT_FOLDER when no folder specified."""
    note = Note(title="Sin carpeta")
    assert note.folder == DEFAULT_FOLDER


def test_note_custom_folder():
    """Note can be created with custom folder."""
    note = Note(title="Nota personal", folder="Personal")
    assert note.folder == "Personal"


def test_note_has_created_timestamp():
    """Note has created timestamp on creation."""
    note = Note(title="Nueva nota")
    assert note.created is not None
    # Verify it's a valid ISO format datetime
    parsed = datetime.fromisoformat(note.created)
    assert parsed is not None


def test_note_has_modified_timestamp():
    """Note has modified timestamp on creation (should be close to created)."""
    note = Note(title="Nueva nota")
    assert note.modified is not None
    # Both timestamps should exist and be valid ISO format
    # They may differ by microseconds due to creation timing
    created_dt = datetime.fromisoformat(note.created)
    modified_dt = datetime.fromisoformat(note.modified)
    # Both should be within 1 second of each other (same creation moment)
    assert abs((modified_dt - created_dt).total_seconds()) < 1


def test_to_dict_includes_all_fields():
    """Note.to_dict() returns all fields."""
    note = Note(
        title="Test Note",
        content="Some content",
        folder="Work"
    )
    d = note.to_dict()
    assert "title" in d
    assert "content" in d
    assert "folder" in d
    assert "created" in d
    assert "modified" in d
    assert "pinned" in d
    assert "id" in d
    assert d["id"]
    assert d["pinned"] is False
    assert d["title"] == "Test Note"
    assert d["content"] == "Some content"
    assert d["folder"] == "Work"


def test_from_dict_creates_note():
    """Note.from_dict() creates a Note from dictionary."""
    data = {
        "title": "Desde dict",
        "content": "Contenido",
        "folder": "TestFolder",
        "created": "2024-01-01T10:00:00",
        "modified": "2024-01-02T15:30:00"
    }
    note = Note.from_dict(data)
    assert note.title == "Desde dict"
    assert note.content == "Contenido"
    assert note.folder == "TestFolder"
    assert note.created == "2024-01-01T10:00:00"
    assert note.modified == "2024-01-02T15:30:00"


def test_from_dict_defaults_missing_fields():
    """Note.from_dict() uses defaults for missing optional fields."""
    data = {"title": "Minimal"}
    note = Note.from_dict(data)
    assert note.title == "Minimal"
    assert note.content == ""
    assert note.folder == DEFAULT_FOLDER
    assert note.created is not None
    assert note.modified is not None


def test_roundtrip_preserves_all_fields():
    """Note survives to_dict -> from_dict roundtrip."""
    original = Note(
        title="Roundtrip Test",
        content="Content to preserve",
        folder="Important"
    )
    restored = Note.from_dict(original.to_dict())
    assert restored.title == original.title
    assert restored.content == original.content
    assert restored.folder == original.folder
    assert restored.created == original.created
    assert restored.modified == original.modified
    assert restored.id == original.id


def test_update_content_title_only():
    """update_content can update only title."""
    note = Note(title="Original", content="Content")
    note.update_content(title="Nuevo título")
    assert note.title == "Nuevo título"
    assert note.content == "Content"
    assert note.modified != note.created  # modified should be updated


def test_update_content_content_only():
    """update_content can update only content."""
    note = Note(title="Title", content="Original")
    note.update_content(content="Nuevo contenido")
    assert note.title == "Title"
    assert note.content == "Nuevo contenido"


def test_update_content_folder_only():
    """update_content can update only folder."""
    note = Note(title="Title", folder="Old")
    note.update_content(folder="New")
    assert note.folder == "New"


def test_update_content_updates_modified_timestamp():
    """update_content updates the modified timestamp."""
    note = Note(title="Test")
    original_modified = note.modified
    # Small delay to ensure different timestamp
    import time
    time.sleep(0.01)
    note.update_content(content="Updated")
    assert note.modified > original_modified


def test_update_content_no_change_keeps_modified():
    """update_content with no changes still updates modified timestamp."""
    note = Note(title="Test")
    note.update_content()
    assert note.modified >= note.created

def test_note_pinned_default_false():
    note = Note(title="X")
    assert note.pinned is False


def test_note_pin_roundtrip_dict():
    note = Note(title="Fija", pinned=True)
    d = note.to_dict()
    assert d["pinned"] is True
    restored = Note.from_dict(d)
    assert restored.pinned is True


def test_note_from_dict_missing_pinned():
    """Legacy notes without pinned field default to False."""
    note = Note.from_dict({"title": "Old", "content": ""})
    assert note.pinned is False


def test_note_sort_key_pins_first():
    a = Note(title="A", pinned=False, modified="2024-01-01T00:00:00")
    b = Note(title="B", pinned=True, modified="2023-01-01T00:00:00")
    assert b.sort_key < a.sort_key


def test_note_gets_stable_id():
    note = Note(title="hola")
    assert note.id
    restored = Note.from_dict({"title": "old"})
    assert restored.id
    again = Note.from_dict(restored.to_dict())
    assert again.id == restored.id


def test_note_linked_task_id_roundtrip():
    note = Note(title="Ligada", linked_task_id="task-abc")
    d = note.to_dict()
    assert d["linked_task_id"] == "task-abc"
    assert Note.from_dict(d).linked_task_id == "task-abc"


def test_task_gets_stable_id():
    from todo_widget.models import Task
    t = Task(text="hola")
    assert t.id
    restored = Task.from_dict({"text": "old"})  # legacy without id
    assert restored.id
    again = Task.from_dict(restored.to_dict())
    assert again.id == restored.id
