"""Data persistence layer with caching."""

import json
import os
from typing import List, Tuple

from .constants import DATA_DIR
from .models import Task, Note


class ConfigStore:
    def __init__(self, path: str):
        self._path = path
        self._cache = None

    def load(self) -> dict:
        if self._cache is not None:
            return self._cache
        if not os.path.exists(self._path):
            self._cache = {}
            return self._cache
        try:
            with open(self._path, "r") as f:
                self._cache = json.load(f)
        except (json.JSONDecodeError, IOError):
            self._cache = {}
        return self._cache

    def save(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = self._path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self._cache or {}, f, indent=2)
        os.replace(tmp, self._path)

    def get(self, key, default=None):
        return self.load().get(key, default)

    def set(self, key, value):
        data = self.load()
        data[key] = value
        self.save()

    def update(self, values: dict):
        data = self.load()
        data.update(values)
        self.save()

    def invalidate(self):
        self._cache = None


class TaskStore:
    def __init__(self, path: str):
        self._path = path
        self._tasks: List[Task] = []
        self._loaded = False

    @property
    def tasks(self) -> List[Task]:
        if not self._loaded:
            self._load()
        return self._tasks

    def _load(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        if not os.path.exists(self._path):
            self._tasks = []
            self._loaded = True
            return
        try:
            with open(self._path, "r") as f:
                raw = json.load(f)
                self._tasks = [Task.from_dict(t) for t in raw]
        except (json.JSONDecodeError, IOError):
            self._tasks = []
        self._loaded = True

    def save(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = self._path + ".tmp"
        with open(tmp, "w") as f:
            json.dump([t.to_dict() for t in self._tasks], f, indent=2, ensure_ascii=False)
        os.replace(tmp, self._path)

    def add(self, task: Task):
        self.tasks.append(task)
        self.save()

    def remove(self, index: int):
        if 0 <= index < len(self.tasks):
            del self.tasks[index]
            self.save()

    def remove_completed(self, folder: str):
        self._tasks = [t for t in self.tasks if not (t.done and t.folder == folder)]
        self.save()

    def get_folders(self, config_folders: list) -> list:
        from .constants import DEFAULT_FOLDER
        folders = {t.folder for t in self.tasks}
        folders.add(DEFAULT_FOLDER)
        for f in config_folders:
            folders.add(f)
        return sorted(folders)

    def sorted_with_indices(self):
        return sorted(enumerate(self.tasks), key=lambda x: x[1].sort_key)

    def search_tasks(self, query: str) -> List[Tuple[int, Task]]:
        """Return (index, task) pairs matching query substring (case-insensitive).

        If query is empty or None, returns all tasks with their original indices.
        """
        if not query:
            return list(enumerate(self.tasks))
        q = query.lower()
        return [(i, t) for i, t in enumerate(self.tasks) if q in t.text.lower()]


class NoteStore:
    def __init__(self, path: str):
        self._path = path
        self._notes: List[Note] = []
        self._loaded = False

    @property
    def notes(self) -> List[Note]:
        if not self._loaded:
            self._load()
        return self._notes

    def _load(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        if not os.path.exists(self._path):
            self._notes = []
            self._loaded = True
            return
        try:
            with open(self._path, "r") as f:
                raw = json.load(f)
                self._notes = [Note.from_dict(n) for n in raw]
        except (json.JSONDecodeError, IOError):
            self._notes = []
        self._loaded = True

    def save(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = self._path + ".tmp"
        with open(tmp, "w") as f:
            json.dump([n.to_dict() for n in self._notes], f, indent=2, ensure_ascii=False)
        os.replace(tmp, self._path)

    def add(self, note: Note):
        self.notes.append(note)
        self.save()

    def remove(self, index: int):
        if 0 <= index < len(self.notes):
            del self.notes[index]
            self.save()

    def get_note(self, index: int) -> Note:
        if 0 <= index < len(self.notes):
            return self.notes[index]
        return None

    def update_note(self, index: int, title: str = None, content: str = None, folder: str = None):
        if 0 <= index < len(self.notes):
            self.notes[index].update_content(title, content, folder)
            self.save()

    def list_notes(self, folder: str = None) -> List[Note]:
        if folder is None:
            return self.notes
        return [n for n in self.notes if n.folder == folder]

    def get_folders(self) -> List[str]:
        folders = {n.folder for n in self.notes}
        from .constants import DEFAULT_FOLDER
        folders.add(DEFAULT_FOLDER)
        return sorted(folders)

    def search_notes(self, query: str) -> List[Note]:
        if not query:
            return self.notes
        query_lower = query.lower()
        return [
            n for n in self.notes
            if query_lower in n.title.lower() or query_lower in n.content.lower()
        ]

    def export_to_markdown(self, index: int, file_path: str) -> bool:
        note = self.get_note(index)
        if note is None:
            return False
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(f"# {note.title}\n\n")
                f.write(f"*Carpeta: {note.folder}*\n")
                f.write(f"*Creado: {note.created}*\n")
                f.write(f"*Modificado: {note.modified}*\n\n")
                f.write("---\n\n")
                f.write(note.content)
            return True
        except IOError:
            return False
