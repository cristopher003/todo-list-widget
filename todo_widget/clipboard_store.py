"""Clipboard history stored apart from tasks.json and notes.json.

The directory is mode 0700 and files are 0600. Images live as PNG files, not
inside notes.json or history.json.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import uuid
from typing import Dict, List, Optional

from .constants import (
    CLIPBOARD_IMAGE_MAX_BYTES,
    CLIPBOARD_LIMIT,
    CLIPBOARD_TEXT_MAX,
)

DIR_MODE = 0o700
FILE_MODE = 0o600
META_NAME = "history.json"


def default_clipboard_dir() -> str:
    override = os.environ.get("TODO_WIDGET_CLIPBOARD_DIR")
    if override:
        return os.path.abspath(override)
    from .constants import CLIPBOARD_DIR
    return CLIPBOARD_DIR


def _chmod_dir(path: str) -> None:
    os.makedirs(path, mode=DIR_MODE, exist_ok=True)
    os.chmod(path, DIR_MODE)


def _write_private_bytes(path: str, data: bytes) -> None:
    directory = os.path.dirname(path)
    if directory:
        _chmod_dir(directory)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, FILE_MODE)
    try:
        os.chmod(tmp, FILE_MODE)
        with os.fdopen(fd, "wb") as handle:
            fd = None
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    finally:
        if fd is not None:
            os.close(fd)
    os.replace(tmp, path)
    os.chmod(path, FILE_MODE)


def _write_private_json(path: str, data) -> None:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    _write_private_bytes(path, payload)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _preview_text(text: str, limit: int = 160) -> str:
    compact = " ".join(text.split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1] + "…"


class ClipboardStore:
    """In-memory list plus private files under one directory."""

    def __init__(
        self,
        directory: Optional[str] = None,
        limit: int = CLIPBOARD_LIMIT,
        text_max: int = CLIPBOARD_TEXT_MAX,
        image_max_bytes: int = CLIPBOARD_IMAGE_MAX_BYTES,
    ):
        self.directory = os.path.abspath(directory or default_clipboard_dir())
        self.limit = max(1, int(limit))
        self.text_max = int(text_max)
        self.image_max_bytes = int(image_max_bytes)
        self.meta_path = os.path.join(self.directory, META_NAME)
        self.images_dir = os.path.join(self.directory, "images")
        self.thumbs_dir = os.path.join(self.directory, "thumbs")
        self._items: List[Dict] = []
        self._lock = threading.Lock()
        self.load_error = None

    def load(self) -> None:
        _chmod_dir(self.directory)
        _chmod_dir(self.images_dir)
        _chmod_dir(self.thumbs_dir)
        self.load_error = None
        if not os.path.exists(self.meta_path):
            self._items = []
            return
        try:
            os.chmod(self.meta_path, FILE_MODE)
            with open(self.meta_path, "r", encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            self.load_error = str(exc)
            self._items = []
            return
        items = raw.get("items", raw) if isinstance(raw, dict) else raw
        if not isinstance(items, list):
            self.load_error = "historial inválido"
            self._items = []
            return
        cleaned = []
        for item in items:
            if isinstance(item, dict) and item.get("id") and item.get("kind") in ("text", "image"):
                cleaned.append(item)
        with self._lock:
            self._items = cleaned

    def items(self) -> List[Dict]:
        with self._lock:
            return [dict(item) for item in self._ordered_unlocked()]

    def search(self, query: str) -> List[Dict]:
        needle = (query or "").strip().lower()
        rows = self.items()
        if not needle:
            return rows
        matched = []
        for item in rows:
            hay = " ".join(
                [
                    str(item.get("text") or ""),
                    str(item.get("preview") or ""),
                    str(item.get("kind") or ""),
                    "imagen" if item.get("kind") == "image" else "texto",
                    f"{item.get('width') or ''}x{item.get('height') or ''}",
                ]
            ).lower()
            if needle in hay:
                matched.append(item)
        return matched

    def get(self, item_id: str) -> Optional[Dict]:
        with self._lock:
            for item in self._items:
                if item.get("id") == item_id:
                    return dict(item)
        return None

    def add_text(self, text: Optional[str], bump: bool = True) -> Optional[Dict]:
        if text is None:
            return None
        if not str(text).strip():
            return None
        value = str(text)
        if len(value) > self.text_max:
            value = value[: self.text_max]
        digest = _sha256_text(value)
        with self._lock:
            existing = self._find_hash_unlocked(digest)
            if existing is not None:
                if bump:
                    existing["created"] = time.time()
                    self._save_unlocked()
                return dict(existing)
            item = {
                "id": uuid.uuid4().hex,
                "kind": "text",
                "text": value,
                "preview": _preview_text(value),
                "hash": digest,
                "pinned": False,
                "created": time.time(),
                "image": None,
                "thumb": None,
                "width": None,
                "height": None,
            }
            self._items.insert(0, item)
            self._trim_unlocked()
            self._save_unlocked()
            return dict(item)

    def add_image_png(
        self,
        png_bytes: bytes,
        width: int,
        height: int,
        thumb_png: Optional[bytes] = None,
        bump: bool = True,
    ) -> Optional[Dict]:
        if not png_bytes:
            return None
        if len(png_bytes) > self.image_max_bytes:
            return None
        digest = _sha256_bytes(png_bytes)
        with self._lock:
            existing = self._find_hash_unlocked(digest)
            if existing is not None:
                if bump:
                    existing["created"] = time.time()
                    self._save_unlocked()
                return dict(existing)
            item_id = uuid.uuid4().hex
            image_rel = os.path.join("images", f"{item_id}.png")
            thumb_rel = os.path.join("thumbs", f"{item_id}.png")
            image_path = os.path.join(self.directory, image_rel)
            thumb_path = os.path.join(self.directory, thumb_rel)
            _write_private_bytes(image_path, png_bytes)
            if thumb_png:
                _write_private_bytes(thumb_path, thumb_png)
            else:
                thumb_rel = None
            preview = f"Imagen {int(width)}×{int(height)}"
            item = {
                "id": item_id,
                "kind": "image",
                "text": preview,
                "preview": preview,
                "hash": digest,
                "pinned": False,
                "created": time.time(),
                "image": image_rel,
                "thumb": thumb_rel,
                "width": int(width),
                "height": int(height),
            }
            self._items.insert(0, item)
            self._trim_unlocked()
            self._save_unlocked()
            return dict(item)

    def set_pinned(self, item_id: str, pinned: bool) -> Optional[Dict]:
        with self._lock:
            for item in self._items:
                if item.get("id") == item_id:
                    item["pinned"] = bool(pinned)
                    self._trim_unlocked()
                    self._save_unlocked()
                    return dict(item)
        return None

    def remove(self, item_id: str) -> bool:
        with self._lock:
            for index, item in enumerate(self._items):
                if item.get("id") == item_id:
                    self._delete_files_unlocked(item)
                    del self._items[index]
                    self._save_unlocked()
                    return True
        return False

    def clear_unpinned(self) -> int:
        """Remove every unpinned entry and its saved files. Pinned stay."""
        with self._lock:
            kept = []
            removed = 0
            for item in self._items:
                if item.get("pinned"):
                    kept.append(item)
                else:
                    self._delete_files_unlocked(item)
                    removed += 1
            if not removed:
                return 0
            self._items = kept
            self._save_unlocked()
            return removed

    def image_path(self, item: Dict) -> Optional[str]:
        rel = item.get("image")
        if not rel:
            return None
        return os.path.join(self.directory, rel)

    def thumb_path(self, item: Dict) -> Optional[str]:
        rel = item.get("thumb") or item.get("image")
        if not rel:
            return None
        return os.path.join(self.directory, rel)

    def payload(self, item_id: str) -> Optional[tuple]:
        item = self.get(item_id)
        if item is None:
            return None
        if item.get("kind") == "image":
            path = self.image_path(item)
            if not path or not os.path.exists(path):
                return None
            return ("image", path)
        return ("text", item.get("text") or "")

    def _ordered_unlocked(self) -> List[Dict]:
        pinned = [item for item in self._items if item.get("pinned")]
        rest = [item for item in self._items if not item.get("pinned")]
        pinned.sort(key=lambda item: item.get("created") or 0, reverse=True)
        rest.sort(key=lambda item: item.get("created") or 0, reverse=True)
        return pinned + rest

    def _find_hash_unlocked(self, digest: str) -> Optional[Dict]:
        for item in self._items:
            if item.get("hash") == digest:
                return item
        return None

    def _trim_unlocked(self) -> None:
        unpinned = [item for item in self._items if not item.get("pinned")]
        unpinned.sort(key=lambda item: item.get("created") or 0, reverse=True)
        extra = unpinned[self.limit :]
        extra_ids = {item.get("id") for item in extra}
        if not extra_ids:
            return
        kept = []
        for item in self._items:
            if item.get("id") in extra_ids:
                self._delete_files_unlocked(item)
            else:
                kept.append(item)
        self._items = kept

    def _delete_files_unlocked(self, item: Dict) -> None:
        for key in ("image", "thumb"):
            rel = item.get(key)
            if not rel:
                continue
            path = os.path.join(self.directory, rel)
            try:
                os.remove(path)
            except OSError:
                pass

    def _save_unlocked(self) -> None:
        _chmod_dir(self.directory)
        _chmod_dir(self.images_dir)
        _chmod_dir(self.thumbs_dir)
        _write_private_json(self.meta_path, {"items": self._items})
