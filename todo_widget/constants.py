"""Constants and configuration defaults."""

import os

DATA_DIR = os.path.expanduser("~/.local/share/todo-widget")
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")
NOTES_FILE = os.path.join(DATA_DIR, "notes.json")

DEFAULT_WIDTH = 300
DEFAULT_HEIGHT = 500
MIN_WIDTH = 250
MIN_HEIGHT = 350

PRIORITIES = {
    "high":   {"label": "\u25cf", "order": 0},
    "medium": {"label": "\u25cf", "order": 1},
    "low":    {"label": "\u25cf", "order": 2},
    "none":   {"label": "\u25cb", "order": 3},
}

POMODORO_WORK = 25 * 60
POMODORO_BREAK = 5 * 60
POMODORO_LONG_BREAK = 15 * 60

DEFAULT_FOLDER = "General"
TODAY_FOLDER = "📅 Hoy"

FAB_SIZE = 48

DEFAULT_NOTIFICATION_CONFIG = {
    "enabled": True,
    "upcoming_enabled": True,
    "upcoming_minutes": [60, 1440],
    "periodic_enabled": False,
    "periodic_interval_minutes": 60,
    "morning_enabled": True,
    "morning_time": "09:00",
    "sound_enabled": True,
    "sound_name": "dialog-information",
    "visual_enabled": True,
    "visual_duration_ms": 3000,
}
