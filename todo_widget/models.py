"""Task and Note models with date utilities."""

from dataclasses import dataclass, field
from datetime import datetime, date, timedelta
from typing import Optional, List

from .constants import DEFAULT_FOLDER, PRIORITIES


@dataclass
class Task:
    text: str
    done: bool = False
    priority: str = "none"
    due: Optional[str] = None
    created: str = field(default_factory=lambda: datetime.now().isoformat())
    completed_at: Optional[str] = None
    folder: str = DEFAULT_FOLDER
    reminders: Optional[list] = None
    last_notified: Optional[str] = None
    notes: str = ""

    def toggle(self):
        self.done = not self.done
        self.completed_at = datetime.now().isoformat() if self.done else None

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "done": self.done,
            "priority": self.priority,
            "due": self.due,
            "created": self.created,
            "completed_at": self.completed_at,
            "folder": self.folder,
            "reminders": self.reminders,
            "last_notified": self.last_notified,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Task":
        return cls(
            text=d["text"],
            done=d.get("done", False),
            priority=d.get("priority", "none"),
            due=d.get("due"),
            created=d.get("created", datetime.now().isoformat()),
            completed_at=d.get("completed_at"),
            folder=d.get("folder", DEFAULT_FOLDER),
            reminders=d.get("reminders"),
            last_notified=d.get("last_notified"),
            notes=d.get("notes", ""),
        )

    @property
    def sort_key(self):
        return (
            1 if self.done else 0,
            PRIORITIES.get(self.priority, {}).get("order", 3),
            self.due or "9999-99-99",
        )


@dataclass
class Note:
    title: str
    content: str = ""
    folder: str = DEFAULT_FOLDER
    created: str = field(default_factory=lambda: datetime.now().isoformat())
    modified: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "content": self.content,
            "folder": self.folder,
            "created": self.created,
            "modified": self.modified,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Note":
        return cls(
            title=d["title"],
            content=d.get("content", ""),
            folder=d.get("folder", DEFAULT_FOLDER),
            created=d.get("created", datetime.now().isoformat()),
            modified=d.get("modified", datetime.now().isoformat()),
        )

    def update_content(self, title: str = None, content: str = None, folder: str = None):
        if title is not None:
            self.title = title
        if content is not None:
            self.content = content
        if folder is not None:
            self.folder = folder
        self.modified = datetime.now().isoformat()


def parse_due(text: str) -> Optional[str]:
    if not text:
        return None
    text = text.lower().strip()
    today = date.today()

    if text in ("hoy", "today"):
        return today.isoformat()
    if text in ("mañana", "manana", "tomorrow"):
        return (today + timedelta(days=1)).isoformat()

    days_es = {
        "lunes": 0, "martes": 1, "miercoles": 2, "miércoles": 2,
        "jueves": 3, "viernes": 4, "sabado": 5, "sábado": 5, "domingo": 6,
    }
    if text in days_es:
        diff = (days_es[text] - today.weekday()) % 7 or 7
        return (today + timedelta(days=diff)).isoformat()

    for fmt in ("%d/%m/%Y", "%d/%m", "%Y-%m-%d"):
        try:
            d = datetime.strptime(text, fmt).date()
            if fmt == "%d/%m":
                d = d.replace(year=today.year)
                if d < today:
                    d = d.replace(year=today.year + 1)
            return d.isoformat()
        except ValueError:
            continue
    return None


def format_due(due_str: Optional[str], theme: dict) -> str:
    if not due_str:
        return ""
    try:
        due = date.fromisoformat(due_str)
    except ValueError:
        return ""
    today = date.today()
    diff = (due - today).days
    if diff < 0:
        return f"<span foreground='{theme['due_overdue']}'>vencida ({-diff}d)</span>"
    elif diff == 0:
        return f"<span foreground='{theme['due_today']}'>hoy</span>"
    elif diff == 1:
        return f"<span foreground='{theme['due_tomorrow']}'>mañana</span>"
    elif diff <= 7:
        return f"<span foreground='{theme['due_week']}'>{due.strftime('%a')}</span>"
    else:
        return f"<span foreground='{theme['due_far']}'>{due.strftime('%d/%m')}</span>"
