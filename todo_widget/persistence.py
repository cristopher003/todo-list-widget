"""Data persistence layer with caching."""

import json
import os
import shutil
import sys
import threading
from typing import List, Optional, Tuple

from .constants import DATA_DIR, TODAY_FOLDER
from .models import Task, Note, is_today_task


def atomic_write_json(path: str, data) -> None:
    """Write JSON compactly via temp file + replace. fsync before replace."""
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _read_json_file(path: str):
    """Return (data, error). Empty/missing files are treated as empty data.

    error is a string when the file exists and cannot be parsed.
    """
    if not os.path.exists(path):
        return None, None
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
    except IOError as exc:
        return None, str(exc)
    if not content.strip():
        return None, None
    try:
        return json.loads(content), None
    except (json.JSONDecodeError, ValueError) as exc:
        return None, str(exc)


def _backup_corrupt(path: str) -> Optional[str]:
    bak = path + ".bak"
    try:
        shutil.copy2(path, bak)
        return bak
    except OSError:
        return None


def _warn(message: str) -> None:
    print(message, file=sys.stderr)


class _JsonStore:
    """Shared load/save flags for JSON list stores."""

    def __init__(self, path: str):
        self._path = path
        self._loaded = False
        self._save_blocked = False
        self.load_error = None
        self._write_lock = threading.Lock()
        self._save_gen = 0
        self._written_gen = 0
        self._pending_payload = None

    @property
    def save_blocked(self) -> bool:
        return self._save_blocked

    def _mark_corrupt(self, reason: str) -> None:
        bak = _backup_corrupt(self._path)
        bak_txt = f" Copia: {bak}." if bak else ""
        self.load_error = (
            f"{os.path.basename(self._path)} está dañado ({reason}). "
            f"Se conservó el archivo original.{bak_txt} "
            f"No se sobrescribirá con una lista vacía."
        )
        _warn(self.load_error)
        self._save_blocked = True
        self._loaded = True

    def _payload(self):
        raise NotImplementedError

    def save(self) -> None:
        if self._save_blocked:
            _warn(self.load_error or "Guardado bloqueado: archivo dañado.")
            return
        os.makedirs(DATA_DIR, exist_ok=True)
        self._save_gen += 1
        gen = self._save_gen
        payload = self._payload()
        with self._write_lock:
            atomic_write_json(self._path, payload)
            self._written_gen = gen
            self._pending_payload = payload

    def save_background(self) -> None:
        """Snapshot on the caller thread; write JSON off-thread."""
        if self._save_blocked:
            return
        self._save_gen += 1
        gen = self._save_gen
        self._pending_payload = self._payload()
        path = self._path

        def _write():
            with self._write_lock:
                if gen != self._save_gen:
                    return
                payload = self._pending_payload
                if payload is None:
                    return
                try:
                    os.makedirs(DATA_DIR, exist_ok=True)
                    atomic_write_json(path, payload)
                    self._written_gen = gen
                except OSError as exc:
                    _warn(f"No se pudo guardar {path}: {exc}")

        threading.Thread(target=_write, daemon=True, name="todo-json-save").start()

    def flush(self, timeout: float = 2.0) -> None:
        """Wait for background writes, then sync-save the latest snapshot."""
        if self._save_blocked:
            return
        deadline_ok = self._write_lock.acquire(timeout=timeout)
        try:
            if self._pending_payload is not None and self._written_gen < self._save_gen:
                try:
                    os.makedirs(DATA_DIR, exist_ok=True)
                    atomic_write_json(self._path, self._pending_payload)
                    self._written_gen = self._save_gen
                except OSError as exc:
                    _warn(f"No se pudo guardar {self._path}: {exc}")
            elif not self._loaded:
                return
            else:
                # Ensure on-disk matches current in-memory data
                try:
                    os.makedirs(DATA_DIR, exist_ok=True)
                    atomic_write_json(self._path, self._payload())
                except OSError as exc:
                    _warn(f"No se pudo guardar {self._path}: {exc}")
        finally:
            if deadline_ok:
                self._write_lock.release()


class ConfigStore(_JsonStore):
    def __init__(self, path: str):
        super().__init__(path)
        self._cache = None

    def load(self) -> dict:
        if self._cache is not None:
            return self._cache
        os.makedirs(DATA_DIR, exist_ok=True)
        data, error = _read_json_file(self._path)
        if error:
            self._mark_corrupt(error)
            self._cache = {}
            return self._cache
        if data is None:
            self._cache = {}
            self._loaded = True
            return self._cache
        if not isinstance(data, dict):
            self._mark_corrupt("el contenido no es un objeto JSON")
            self._cache = {}
            return self._cache
        self._cache = data
        self._loaded = True
        return self._cache

    def _payload(self):
        return self._cache or {}

    def save(self):
        if self._save_blocked:
            _warn(self.load_error or "Guardado de config bloqueado: archivo dañado.")
            return
        os.makedirs(DATA_DIR, exist_ok=True)
        # Config is small and edited rarely; compact write is still safe.
        atomic_write_json(self._path, self._cache or {})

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
        self._loaded = False


class TaskStore(_JsonStore):
    def __init__(self, path: str):
        super().__init__(path)
        self._tasks: List[Task] = []

    @property
    def tasks(self) -> List[Task]:
        if not self._loaded:
            self._load()
        return self._tasks

    def _load(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        data, error = _read_json_file(self._path)
        if error:
            self._tasks = []
            self._mark_corrupt(error)
            return
        if data is None:
            self._tasks = []
            self._loaded = True
            return
        if not isinstance(data, list):
            self._tasks = []
            self._mark_corrupt("el contenido no es una lista JSON")
            return
        try:
            needs_id_save = any(isinstance(t, dict) and not t.get("id") for t in data)
            self._tasks = [Task.from_dict(t) for t in data]
        except (KeyError, TypeError, ValueError) as exc:
            self._tasks = []
            self._mark_corrupt(str(exc))
            return
        self._loaded = True
        if needs_id_save:
            self.save()

    def _payload(self):
        return [t.to_dict() for t in self._tasks]

    def add(self, task: Task):
        self.tasks.append(task)
        self.save()

    def remove(self, index: int):
        if 0 <= index < len(self.tasks):
            del self.tasks[index]
            self.save()

    def remove_completed(self, folder: str):
        if folder == TODAY_FOLDER:
            self._tasks = [
                t for t in self.tasks if not (t.done and is_today_task(t))
            ]
        else:
            self._tasks = [
                t for t in self.tasks if not (t.done and t.folder == folder)
            ]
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

    def index_of_id(self, task_id: str) -> Optional[int]:
        if not task_id:
            return None
        for i, task in enumerate(self.tasks):
            if task.id == task_id:
                return i
        return None

    def search_tasks(self, query: str) -> List[Tuple[int, Task]]:
        """Return (index, task) pairs matching query in text or short detail.

        Search is global (all folders). The task list UI keeps today's
        folder-scoped filter after calling this.
        If query is empty or None, returns all tasks with their original indices.
        """
        if not query:
            return list(enumerate(self.tasks))
        q = query.lower()
        return [
            (i, t) for i, t in enumerate(self.tasks)
            if q in (t.text or "").lower() or q in (t.notes or "").lower()
        ]


class NoteStore(_JsonStore):
    def __init__(self, path: str):
        super().__init__(path)
        self._notes: List[Note] = []

    @property
    def notes(self) -> List[Note]:
        if not self._loaded:
            self._load()
        return self._notes

    def _load(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        data, error = _read_json_file(self._path)
        if error:
            self._notes = []
            self._mark_corrupt(error)
            return
        if data is None:
            self._notes = []
            self._loaded = True
            return
        if not isinstance(data, list):
            self._notes = []
            self._mark_corrupt("el contenido no es una lista JSON")
            return
        try:
            needs_id_save = any(isinstance(n, dict) and not n.get("id") for n in data)
            self._notes = [Note.from_dict(n) for n in data]
        except (KeyError, TypeError, ValueError) as exc:
            self._notes = []
            self._mark_corrupt(str(exc))
            return
        self._loaded = True
        if needs_id_save:
            self.save()

    def _payload(self):
        return [n.to_dict() for n in self._notes]

    def add(self, note: Note):
        self.notes.append(note)
        self.save()

    def insert(self, index: int, note: Note):
        """Insert note at index (clamped). Used for undo of delete."""
        notes = self.notes
        index = max(0, min(index, len(notes)))
        notes.insert(index, note)
        self.save()

    def remove(self, index: int):
        """Remove note at index. Returns the removed Note, or None."""
        if 0 <= index < len(self.notes):
            note = self.notes.pop(index)
            self.save()
            return note
        return None

    def get_note(self, index: int) -> Note:
        if 0 <= index < len(self.notes):
            return self.notes[index]
        return None

    def find_index_by_id(self, note_id: str) -> Optional[int]:
        if not note_id:
            return None
        for i, note in enumerate(self.notes):
            if note.id == note_id:
                return i
        return None

    def get_note_by_id(self, note_id: str) -> Optional[Note]:
        idx = self.find_index_by_id(note_id)
        if idx is None:
            return None
        return self.notes[idx]

    def update_note(
        self,
        index: int,
        title: str = None,
        content: str = None,
        folder: str = None,
        pinned: bool = None,
        linked_task_id: str = None,
        clear_link: bool = False,
    ):
        if 0 <= index < len(self.notes):
            self.notes[index].update_content(
                title=title,
                content=content,
                folder=folder,
                pinned=pinned,
                linked_task_id=linked_task_id,
                clear_link=clear_link,
            )
            self.save()

    def toggle_pin(self, index: int) -> bool:
        """Toggle pinned flag. Returns new pinned state, or False if missing."""
        note = self.get_note(index)
        if note is None:
            return False
        note.update_content(pinned=not note.pinned)
        self.save()
        return note.pinned

    def find_index_by_task_id(self, task_id: str):
        """Return note index linked to task_id, or None."""
        if not task_id:
            return None
        for i, note in enumerate(self.notes):
            if note.linked_task_id == task_id:
                return i
        return None

    def get_or_create_for_task(self, task) -> int:
        """Return index of note linked to task; create one if missing."""
        from .constants import DEFAULT_FOLDER

        idx = self.find_index_by_task_id(task.id)
        if idx is not None:
            return idx
        folder = task.folder if task.folder != TODAY_FOLDER else DEFAULT_FOLDER
        note = Note(
            title=(task.text or "Sin título")[:80],
            content="",
            folder=folder or DEFAULT_FOLDER,
            linked_task_id=task.id,
        )
        self.add(note)
        return len(self.notes) - 1

    def list_notes(self, folder: str = None) -> List[Note]:
        if folder is None:
            return self.notes
        return [n for n in self.notes if n.folder == folder]

    def get_folders(self, extra_folders: list = None) -> List[str]:
        """Folders from notes + optional task/config folders. Always includes DEFAULT."""
        from .constants import DEFAULT_FOLDER
        folders = {n.folder for n in self.notes if n.folder}
        folders.add(DEFAULT_FOLDER)
        for f in extra_folders or []:
            if f and f != TODAY_FOLDER:
                folders.add(f)
        return sorted(folders)

    def search_notes(self, query: str) -> List[Note]:
        if not query:
            return self.notes
        query_lower = query.lower()
        return [
            n for n in self.notes
            if query_lower in (n.title or "").lower()
            or query_lower in (n.content or "").lower()
        ]

    def search_notes_with_indices(self, query: str) -> List[Tuple[int, Note]]:
        notes = self.notes
        if not query:
            return list(enumerate(notes))
        query_lower = query.lower()
        return [
            (i, n) for i, n in enumerate(notes)
            if query_lower in (n.title or "").lower()
            or query_lower in (n.content or "").lower()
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
