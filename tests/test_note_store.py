"""4.2 Tests for NoteStore."""

import os
import tempfile
import pytest
from todo_widget.models import Note
from todo_widget.persistence import NoteStore
from todo_widget.constants import DEFAULT_FOLDER


@pytest.fixture
def temp_notes_file():
    """Create a temporary file for notes storage."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        temp_path = f.name
    yield temp_path
    # Cleanup
    if os.path.exists(temp_path):
        os.remove(temp_path)
    if os.path.exists(temp_path + ".tmp"):
        os.remove(temp_path + ".tmp")


@pytest.fixture
def note_store(temp_notes_file):
    """Create a NoteStore with temporary file."""
    return NoteStore(temp_notes_file)


def test_create_note_store(note_store):
    """NoteStore can be created."""
    assert note_store is not None
    assert note_store._notes == []
    assert note_store._loaded is False


def test_add_note(note_store):
    """NoteStore.add() adds a note to the list."""
    note = Note(title="Nueva nota", content="Contenido")
    note_store.add(note)
    assert len(note_store.notes) == 1
    assert note_store.notes[0].title == "Nueva nota"


def test_add_multiple_notes(note_store):
    """NoteStore can add multiple notes."""
    note_store.add(Note(title="Nota 1"))
    note_store.add(Note(title="Nota 2"))
    note_store.add(Note(title="Nota 3"))
    assert len(note_store.notes) == 3


def test_remove_note_by_index(note_store):
    """NoteStore.remove() removes note at given index."""
    note_store.add(Note(title="Nota 1"))
    note_store.add(Note(title="Nota 2"))
    note_store.add(Note(title="Nota 3"))
    
    note_store.remove(1)  # Remove second note
    
    assert len(note_store.notes) == 2
    assert note_store.notes[0].title == "Nota 1"
    assert note_store.notes[1].title == "Nota 3"


def test_remove_invalid_index(note_store):
    """NoteStore.remove() does nothing for invalid index."""
    note_store.add(Note(title="Nota 1"))
    note_store.remove(99)  # Out of bounds
    assert len(note_store.notes) == 1


def test_remove_negative_index(note_store):
    """NoteStore.remove() does nothing for negative index."""
    note_store.add(Note(title="Nota 1"))
    note_store.remove(-1)
    assert len(note_store.notes) == 1


def test_get_note_returns_note(note_store):
    """NoteStore.get_note() returns note at valid index."""
    note_store.add(Note(title="Nota 1"))
    note_store.add(Note(title="Nota 2"))
    
    note = note_store.get_note(1)
    assert note is not None
    assert note.title == "Nota 2"


def test_get_note_returns_none_for_invalid_index(note_store):
    """NoteStore.get_note() returns None for invalid index."""
    note_store.add(Note(title="Nota 1"))
    
    assert note_store.get_note(99) is None
    assert note_store.get_note(-1) is None


def test_update_note_title(note_store):
    """NoteStore.update_note() can update note title."""
    note_store.add(Note(title="Original"))
    
    note_store.update_note(0, title="Actualizado")
    
    assert note_store.notes[0].title == "Actualizado"


def test_update_note_content(note_store):
    """NoteStore.update_note() can update note content."""
    note_store.add(Note(title="Titulo", content="Original"))
    
    note_store.update_note(0, content="Nuevo contenido")
    
    assert note_store.notes[0].content == "Nuevo contenido"


def test_update_note_folder(note_store):
    """NoteStore.update_note() can update note folder."""
    note_store.add(Note(title="Titulo", folder="OldFolder"))
    
    note_store.update_note(0, folder="NewFolder")
    
    assert note_store.notes[0].folder == "NewFolder"


def test_update_note_updates_modified_timestamp(note_store):
    """NoteStore.update_note() updates modified timestamp."""
    note_store.add(Note(title="Test"))
    original_modified = note_store.notes[0].modified
    
    import time
    time.sleep(0.01)
    note_store.update_note(0, content="Updated")
    
    assert note_store.notes[0].modified > original_modified


def test_list_notes_returns_all(note_store):
    """NoteStore.list_notes() returns all notes when no folder specified."""
    note_store.add(Note(title="Nota 1", folder="Work"))
    note_store.add(Note(title="Nota 2", folder="Personal"))
    note_store.add(Note(title="Nota 3", folder="Work"))
    
    notes = note_store.list_notes()
    
    assert len(notes) == 3


def test_list_notes_filters_by_folder(note_store):
    """NoteStore.list_notes() filters notes by folder."""
    note_store.add(Note(title="Nota 1", folder="Work"))
    note_store.add(Note(title="Nota 2", folder="Personal"))
    note_store.add(Note(title="Nota 3", folder="Work"))
    
    work_notes = note_store.list_notes(folder="Work")
    
    assert len(work_notes) == 2
    assert all(n.folder == "Work" for n in work_notes)


def test_get_folders_returns_default_folder(note_store):
    """NoteStore.get_folders() includes DEFAULT_FOLDER."""
    note_store.add(Note(title="Nota", folder="Work"))
    
    folders = note_store.get_folders()
    
    assert DEFAULT_FOLDER in folders


def test_get_folders_returns_unique_folders(note_store):
    """NoteStore.get_folders() returns unique sorted folders."""
    note_store.add(Note(title="Nota 1", folder="Work"))
    note_store.add(Note(title="Nota 2", folder="Personal"))
    note_store.add(Note(title="Nota 3", folder="Work"))
    
    folders = note_store.get_folders()
    
    # Should have DEFAULT_FOLDER + Work + Personal
    assert len(folders) >= 3


def test_search_notes_by_title(note_store):
    """NoteStore.search_notes() finds notes by title."""
    note_store.add(Note(title="Receta de pasta"))
    note_store.add(Note(title="Lista de compras"))
    note_store.add(Note(title="Pasta de dientes"))
    
    results = note_store.search_notes("pasta")
    
    assert len(results) == 2
    titles = [n.title for n in results]
    assert "Receta de pasta" in titles
    assert "Pasta de dientes" in titles


def test_search_notes_by_content(note_store):
    """NoteStore.search_notes() finds notes by content."""
    note_store.add(Note(title="Nota 1", content="Comprar leche"))
    note_store.add(Note(title="Nota 2", content="Estudiar python"))
    note_store.add(Note(title="Nota 3", content="Leche condensada"))
    
    results = note_store.search_notes("leche")
    
    assert len(results) == 2


def test_search_notes_case_insensitive(note_store):
    """NoteStore.search_notes() is case insensitive."""
    note_store.add(Note(title="PROYECTO importante"))
    note_store.add(Note(title="otra nota"))
    
    results = note_store.search_notes("proyecto")
    
    assert len(results) == 1
    assert results[0].title == "PROYECTO importante"


def test_search_notes_empty_query_returns_all(note_store):
    """NoteStore.search_notes() returns all notes for empty query."""
    note_store.add(Note(title="Nota 1"))
    note_store.add(Note(title="Nota 2"))
    
    results = note_store.search_notes("")
    
    assert len(results) == 2


def test_export_to_markdown_success(note_store):
    """NoteStore.export_to_markdown() exports note to file."""
    note_store.add(Note(
        title="Mi Nota Exportada",
        content="Contenido de la nota",
        folder="TestFolder"
    ))
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
        export_path = f.name
    
    try:
        result = note_store.export_to_markdown(0, export_path)
        
        assert result is True
        assert os.path.exists(export_path)
        
        with open(export_path, 'r') as f:
            content = f.read()
        
        assert "# Mi Nota Exportada" in content
        assert "Contenido de la nota" in content
        assert "TestFolder" in content
    finally:
        if os.path.exists(export_path):
            os.remove(export_path)


def test_export_to_markdown_invalid_index(note_store):
    """NoteStore.export_to_markdown() returns False for invalid index."""
    md_path = os.path.join(os.path.dirname(note_store._path), "nonexistent_note.md")
    result = note_store.export_to_markdown(99, md_path)
    assert result is False
    # File should not have been created (or should be empty)
    if os.path.exists(md_path):
        with open(md_path, 'r') as f:
            content = f.read()
        assert content == ""


def test_persistence_saves_to_file(note_store):
    """NoteStore.save() persists notes to file."""
    note_store.add(Note(title="Persistente"))
    note_store.save()
    
    # Create new store instance with same file
    store2 = NoteStore(note_store._path)
    
    assert len(store2.notes) == 1
    assert store2.notes[0].title == "Persistente"


def test_persistence_loads_existing_notes(note_store):
    """NoteStore loads existing notes on first access."""
    note_store.add(Note(title="Nota 1"))
    note_store.add(Note(title="Nota 2"))
    note_store.save()
    
    # Create fresh store
    store2 = NoteStore(note_store._path)
    # Access notes property to trigger load
    _ = store2.notes
    
    assert len(store2.notes) == 2


def test_notes_property_triggers_load(note_store):
    """Accessing notes property loads from file if not loaded."""
    note_store.add(Note(title="Test"))
    note_store.save()
    
    # Create new store
    store2 = NoteStore(note_store._path)
    # Before accessing notes, _loaded should be False
    assert store2._loaded is False
    
    # Access notes - should trigger load
    _ = store2.notes
    assert store2._loaded is True
    assert len(store2.notes) == 1

def test_remove_returns_note_for_undo(note_store):
    """remove() returns the Note so UI can undo."""
    note_store.add(Note(title="A"))
    note_store.add(Note(title="Keep"))
    note_store.add(Note(title="C"))

    removed = note_store.remove(1)
    assert removed is not None
    assert removed.title == "Keep"
    assert len(note_store.notes) == 2
    assert note_store.notes[0].title == "A"
    assert note_store.notes[1].title == "C"

    note_store.insert(1, removed)
    assert len(note_store.notes) == 3
    assert note_store.notes[1].title == "Keep"


def test_insert_clamps_index(note_store):
    """insert() clamps out-of-range indexes."""
    note_store.add(Note(title="Only"))
    note_store.insert(99, Note(title="End"))
    assert note_store.notes[-1].title == "End"
    note_store.insert(-5, Note(title="Start"))
    assert note_store.notes[0].title == "Start"


def test_toggle_pin_persists(note_store):
    note_store.add(Note(title="Pin me"))
    assert note_store.notes[0].pinned is False
    assert note_store.toggle_pin(0) is True
    assert note_store.notes[0].pinned is True
    store2 = NoteStore(note_store._path)
    assert store2.notes[0].pinned is True
    assert store2.toggle_pin(0) is False


def test_get_or_create_for_task_links_once(note_store):
    from todo_widget.models import Task
    task = Task(text="Implementar hybrid", folder="Work")
    i1 = note_store.get_or_create_for_task(task)
    i2 = note_store.get_or_create_for_task(task)
    assert i1 == i2
    assert note_store.notes[i1].linked_task_id == task.id
    assert note_store.notes[i1].folder == "Work"
    assert len(note_store.notes) == 1


def test_get_folders_merges_extra(note_store):
    note_store.add(Note(title="N", folder="Personal"))
    folders = note_store.get_folders(["Work", "Personal", "📅 Hoy"])
    assert "Work" in folders
    assert "Personal" in folders
    assert DEFAULT_FOLDER in folders
    assert "📅 Hoy" not in folders
