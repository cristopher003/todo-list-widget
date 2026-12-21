"""Name and path file index stored in SQLite FTS5.

The GTK thread never walks the disk. Callers rebuild and query from a worker
thread, then deliver results with GLib.idle_add.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from typing import Callable, Iterable, List, Optional, Sequence, Tuple

SKIP_DIR_NAMES = {
    "node_modules",
    "__pycache__",
    ".git",
    ".hg",
    ".svn",
    ".cache",
    ".venv",
    "venv",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".npm",
    ".cargo",
    ".rustup",
    "snap",
    ".mozilla",
    ".thunderbird",
    ".gradle",
    ".android",
    "Trash",
}

Result = Tuple[str, str, str]  # name, path, kind ("file" | "dir")


def default_roots() -> List[str]:
    home = os.path.expanduser("~")
    return [home]


def should_skip_dir(name: str) -> bool:
    if name in SKIP_DIR_NAMES:
        return True
    return name.startswith(".")


def iter_index_entries(roots: Sequence[str]) -> Iterable[Result]:
    """Yield (name, path, kind) for files and directories under roots."""
    seen = set()
    for root in roots:
        root = os.path.abspath(os.path.expanduser(root))
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            dirnames[:] = [d for d in dirnames if not should_skip_dir(d)]
            for dirname in dirnames:
                path = os.path.join(dirpath, dirname)
                if path in seen:
                    continue
                seen.add(path)
                yield dirname, path, "dir"
            for filename in filenames:
                path = os.path.join(dirpath, filename)
                if path in seen:
                    continue
                seen.add(path)
                yield filename, path, "file"


def _connect(db_path: str) -> sqlite3.Connection:
    directory = os.path.dirname(db_path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA temp_store=MEMORY")
    return conn


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)"
    )
    conn.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS entries USING fts5("
        "name, path, kind UNINDEXED, tokenize='unicode61 remove_diacritics 2')"
    )


def _meta_get(conn: sqlite3.Connection, key: str, default: Optional[str] = None):
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row[0] if row else default


def _meta_set(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)",
        (key, value),
    )


def index_exists(db_path: str) -> bool:
    if not os.path.exists(db_path):
        return False
    try:
        conn = _connect(db_path)
        try:
            _ensure_schema(conn)
            count = _meta_get(conn, "count")
            return count is not None and int(count) > 0
        finally:
            conn.close()
    except (sqlite3.Error, ValueError, TypeError):
        return False


def index_count(db_path: str) -> int:
    if not os.path.exists(db_path):
        return 0
    try:
        conn = _connect(db_path)
        try:
            _ensure_schema(conn)
            count = _meta_get(conn, "count", "0")
            return int(count or 0)
        finally:
            conn.close()
    except (sqlite3.Error, ValueError, TypeError):
        return 0


def rebuild_index(
    db_path: str,
    roots: Optional[Sequence[str]] = None,
    progress_cb: Optional[Callable[[int], None]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> int:
    """Walk roots and replace the index. Returns the number of entries."""
    roots = list(roots) if roots is not None else default_roots()
    tmp_path = db_path + ".building"
    for suffix in ("", "-wal", "-shm"):
        leftover = tmp_path + suffix
        if os.path.exists(leftover):
            os.remove(leftover)

    conn = _connect(tmp_path)
    try:
        _ensure_schema(conn)
        conn.execute("DELETE FROM entries")
        batch: List[Tuple[str, str, str]] = []
        count = 0
        for name, path, kind in iter_index_entries(roots):
            if cancel_event is not None and cancel_event.is_set():
                conn.rollback()
                conn.close()
                _remove_db_files(tmp_path)
                return 0
            batch.append((name, path, kind))
            if len(batch) >= 1000:
                conn.executemany(
                    "INSERT INTO entries(name, path, kind) VALUES (?, ?, ?)",
                    batch,
                )
                count += len(batch)
                batch.clear()
                if progress_cb is not None:
                    progress_cb(count)
        if batch:
            conn.executemany(
                "INSERT INTO entries(name, path, kind) VALUES (?, ?, ?)",
                batch,
            )
            count += len(batch)
        _meta_set(conn, "count", str(count))
        _meta_set(conn, "roots", "\n".join(os.path.abspath(r) for r in roots))
        conn.commit()
    finally:
        conn.close()

    for suffix in ("-wal", "-shm"):
        stale = db_path + suffix
        if os.path.exists(stale):
            os.remove(stale)
    os.replace(tmp_path, db_path)
    for suffix in ("-wal", "-shm"):
        src = tmp_path + suffix
        dst = db_path + suffix
        if os.path.exists(src):
            os.replace(src, dst)
    if progress_cb is not None:
        progress_cb(count)
    return count


def _remove_db_files(path: str) -> None:
    for suffix in ("", "-wal", "-shm"):
        candidate = path + suffix
        if os.path.exists(candidate):
            os.remove(candidate)


def _fts_query(raw: str) -> Optional[str]:
    tokens = []
    current = []
    for ch in raw.strip():
        if ch.isalnum() or ch in "._-":
            current.append(ch)
        else:
            if current:
                tokens.append("".join(current))
                current = []
    if current:
        tokens.append("".join(current))
    tokens = [t for t in tokens if t]
    if not tokens:
        return None
    parts = []
    for token in tokens:
        escaped = token.replace('"', '""')
        parts.append(f'"{escaped}"*')
    return " AND ".join(parts)


def _rank(query: str, name: str, path: str) -> Tuple[int, int, str]:
    q = query.strip().lower()
    n = name.lower()
    p = path.lower()
    if n == q:
        bucket = 0
    elif n.startswith(q):
        bucket = 1
    elif q in n:
        bucket = 2
    elif q in p:
        bucket = 3
    else:
        bucket = 4
    return bucket, len(path), path


def search_index(db_path: str, query: str, limit: int = 40) -> List[Result]:
    """Return ranked (name, path, kind) matches. Safe to call off the GTK thread."""
    query = (query or "").strip()
    if not query or not os.path.exists(db_path):
        return []

    match = _fts_query(query)
    conn = _connect(db_path)
    try:
        _ensure_schema(conn)
        rows: List[Result] = []
        if match:
            try:
                fetched = conn.execute(
                    "SELECT name, path, kind FROM entries "
                    "WHERE entries MATCH ? LIMIT ?",
                    (match, max(limit * 8, 80)),
                ).fetchall()
                rows = [(r[0], r[1], r[2] or "file") for r in fetched]
            except sqlite3.OperationalError:
                rows = []
        if not rows:
            like = f"%{query}%"
            fetched = conn.execute(
                "SELECT name, path, kind FROM entries "
                "WHERE name LIKE ? OR path LIKE ? LIMIT ?",
                (like, like, max(limit * 8, 80)),
            ).fetchall()
            rows = [(r[0], r[1], r[2] or "file") for r in fetched]
    finally:
        conn.close()

    rows.sort(key=lambda item: _rank(query, item[0], item[1]))
    return rows[:limit]
