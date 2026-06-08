"""4.3 Integration tests for Notes feature."""

import os
import tempfile
import pytest
from todo_widget.models import Note
from todo_widget.persistence import NoteStore
from todo_widget.constants import DEFAULT_FOLDER


@pytest.fixture
def temp_dir():
    """Create a temporary directory for integration tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


def test_full_note_lifecycle(temp_dir):
    """Test complete lifecycle: create, read, update, delete."""
    notes_file = os.path.join(temp_dir, "notes.json")
    store = NoteStore(notes_file)
    
    # Create
    note = Note(title="Lifecycle Test", content="Initial content")
    store.add(note)
    assert len(store.notes) == 1
    
    # Read
    fetched = store.get_note(0)
    assert fetched.title == "Lifecycle Test"
    assert fetched.content == "Initial content"
    
    # Update
    store.update_note(0, title="Updated Title", content="Updated content")
    updated = store.get_note(0)
    assert updated.title == "Updated Title"
    assert updated.content == "Updated content"
    
    # Delete
    store.remove(0)
    assert len(store.notes) == 0
    assert store.get_note(0) is None


def test_multi_folder_organization(temp_dir):
    """Test organizing notes across multiple folders."""
    notes_file = os.path.join(temp_dir, "notes.json")
    store = NoteStore(notes_file)
    
    # Add notes to different folders
    store.add(Note(title="Work Note 1", folder="Work"))
    store.add(Note(title="Personal Note", folder="Personal"))
    store.add(Note(title="Work Note 2", folder="Work"))
    store.add(Note(title="General Note", folder=DEFAULT_FOLDER))
    
    # Filter by folder
    work_notes = store.list_notes(folder="Work")
    assert len(work_notes) == 2
    
    personal_notes = store.list_notes(folder="Personal")
    assert len(personal_notes) == 1
    
    general_notes = store.list_notes(folder=DEFAULT_FOLDER)
    assert len(general_notes) == 1
    
    # Get all folders
    folders = store.get_folders()
    assert "Work" in folders
    assert "Personal" in folders
    assert DEFAULT_FOLDER in folders


def test_search_integration(temp_dir):
    """Test search functionality with mixed content."""
    notes_file = os.path.join(temp_dir, "notes.json")
    store = NoteStore(notes_file)
    
    # Add various notes
    store.add(Note(
        title="Receta de pasta carbonara",
        content="Necesitas huevos, queso, bacon"
    ))
    store.add(Note(
        title="Ideas para proyecto",
        content="Usar Python y GTK"
    ))
    store.add(Note(
        title="Pasta de dientes",
        content="Comprar en el supermercado"
    ))
    store.add(Note(
        title="Notas de reunión",
        content="Discutir el proyecto Python"
    ))
    
    # Search by title word
    pasta_results = store.search_notes("pasta")
    assert len(pasta_results) == 2
    
    # Search by content word
    python_results = store.search_notes("python")
    assert len(python_results) == 2
    
    # Search by content word only
    huevos_results = store.search_notes("huevos")
    assert len(huevos_results) == 1


def test_export_and_reimport(temp_dir):
    """Test export to markdown and verify content."""
    notes_file = os.path.join(temp_dir, "notes.json")
    store = NoteStore(notes_file)
    
    note = Note(
        title="Nota para exportar",
        content="Este es el contenido\ncon múltiples líneas",
        folder="ExportTest"
    )
    store.add(note)
    
    # Export
    md_path = os.path.join(temp_dir, "exported.md")
    result = store.export_to_markdown(0, md_path)
    
    assert result is True
    assert os.path.exists(md_path)
    
    # Verify content
    with open(md_path, 'r') as f:
        content = f.read()
    
    assert "# Nota para exportar" in content
    assert "Este es el contenido" in content
    assert "con múltiples líneas" in content
    assert "ExportTest" in content


def test_persistence_after_multiple_operations(temp_dir):
    """Test that data persists correctly after many operations."""
    notes_file = os.path.join(temp_dir, "notes.json")
    store = NoteStore(notes_file)
    
    # Add several notes
    for i in range(5):
        store.add(Note(title=f"Nota {i}", content=f"Content {i}"))
    
    # Update some
    store.update_note(0, content="Updated 0")
    store.update_note(2, content="Updated 2")
    
    # Remove one
    store.remove(3)
    
    # Save
    store.save()
    
    # Create new store and verify
    store2 = NoteStore(notes_file)
    assert len(store2.notes) == 4
    assert store2.notes[0].content == "Updated 0"
    assert store2.notes[2].content == "Updated 2"


def test_concurrent_folder_search(temp_dir):
    """Test searching while filtered by folder."""
    notes_file = os.path.join(temp_dir, "notes.json")
    store = NoteStore(notes_file)
    
    # Add notes
    store.add(Note(title="Work Python", folder="Work", content="learning"))
    store.add(Note(title="Personal Python", folder="Personal", content="hobby"))
    store.add(Note(title="Work Java", folder="Work", content="old"))
    
    # Search within Work folder
    work_python = store.search_notes("python")
    work_only = [n for n in work_python if n.folder == "Work"]
    
    assert len(work_only) == 1
    assert work_only[0].title == "Work Python"


def test_empty_search_returns_all(temp_dir):
    """Test that empty search returns all notes."""
    notes_file = os.path.join(temp_dir, "notes.json")
    store = NoteStore(notes_file)
    
    store.add(Note(title="One"))
    store.add(Note(title="Two"))
    store.add(Note(title="Three"))
    
    results = store.search_notes("")
    assert len(results) == 3


def test_multiple_exports(temp_dir):
    """Test exporting multiple notes to different files."""
    notes_file = os.path.join(temp_dir, "notes.json")
    store = NoteStore(notes_file)
    
    store.add(Note(title="Note 1", content="Content 1"))
    store.add(Note(title="Note 2", content="Content 2"))
    store.add(Note(title="Note 3", content="Content 3"))
    
    # Export all three
    for i in range(3):
        md_path = os.path.join(temp_dir, f"note_{i}.md")
        result = store.export_to_markdown(i, md_path)
        assert result is True
        assert os.path.exists(md_path)
    
    # Verify contents
    for i in range(3):
        md_path = os.path.join(temp_dir, f"note_{i}.md")
        with open(md_path, 'r') as f:
            content = f.read()
        assert f"Note {i+1}" in content


def test_search_and_export_flow(temp_dir):
    """Test combined search and export workflow."""
    notes_file = os.path.join(temp_dir, "notes.json")
    store = NoteStore(notes_file)
    
    # Add searchable notes
    store.add(Note(title="Buscar esto", content="content A"))
    store.add(Note(title="Buscar aquello", content="content B"))
    store.add(Note(title="Other", content="content C"))
    
    # Search
    results = store.search_notes("buscar")
    assert len(results) == 2
    
    # Export first search result
    md_path = os.path.join(temp_dir, "search_result.md")
    result = store.export_to_markdown(0, md_path)
    
    assert result is True
    with open(md_path, 'r') as f:
        content = f.read()
    assert "Buscar" in content


def test_large_number_of_notes(temp_dir):
    """Test handling a large number of notes."""
    notes_file = os.path.join(temp_dir, "notes.json")
    store = NoteStore(notes_file)
    
    # Add 100 notes
    for i in range(100):
        store.add(Note(title=f"Nota {i}", content=f"Content {i}"))
    
    assert len(store.notes) == 100
    
    # Search
    results = store.search_notes("50")
    assert len(results) == 1
    
    # Save and reload
    store.save()
    store2 = NoteStore(notes_file)
    assert len(store2.notes) == 100


def test_note_timestamps_persist(temp_dir):
    """Test that created/modified timestamps are preserved."""
    notes_file = os.path.join(temp_dir, "notes.json")
    store = NoteStore(notes_file)
    
    note = Note(title="Timestamp Test", content="testing")
    original_created = note.created
    original_modified = note.modified
    
    store.add(note)
    store.save()
    
    # Reload
    store2 = NoteStore(notes_file)
    loaded_note = store2.notes[0]
    
    assert loaded_note.created == original_created
    assert loaded_note.modified == original_modified