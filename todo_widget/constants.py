"""Constants and configuration defaults."""

import os

DATA_DIR = os.path.expanduser("~/.local/share/todo-widget")
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")
NOTES_FILE = os.path.join(DATA_DIR, "notes.json")
CACHE_DIR = os.path.expanduser("~/.cache/todo-widget")
FILE_INDEX_DB = os.path.join(CACHE_DIR, "file-index.sqlite")
IPC_SOCKET = os.path.join(DATA_DIR, "todo-widget.sock")

DEFAULT_WIDTH = 300
DEFAULT_HEIGHT = 500
MIN_WIDTH = 250
MIN_HEIGHT = 350

# Tamaño cómodo al abrir el bloc de notas (se restaura al cerrar)
NOTES_WIDTH = 420
NOTES_HEIGHT = 560
NOTES_MIN_WIDTH = 320
NOTES_MIN_HEIGHT = 420
NOTES_LIST_HEIGHT = 140
NOTES_SAVE_DEBOUNCE_MS = 500
NOTES_UNDO_MS = 8000
NOTES_FILTER_ALL = "__all__"
SEARCH_DEBOUNCE_MS = 120
TASK_SAVE_DEBOUNCE_MS = 150
FILE_SEARCH_DEBOUNCE_MS = 80
FILE_SEARCH_WIDTH = 680
FILE_SEARCH_HEIGHT = 460
FILE_SEARCH_PANEL_WIDTH = 480
FILE_SEARCH_PANEL_HEIGHT = 560
FILE_SEARCH_PANEL_MIN_WIDTH = 360
FILE_SEARCH_PANEL_MIN_HEIGHT = 420
FILE_SEARCH_LIMIT = 40
FILE_SEARCH_HOTKEY_LABEL = "Ctrl+Alt+Espacio"
SCREENSHOT_DIR = os.path.join(DATA_DIR, "screenshots")
SCREENSHOT_HIDE_MS = 120
SCREENSHOT_HIDE_MAX_WAIT_MS = 800
SCREENSHOT_EDITOR_WIDTH = 980
SCREENSHOT_EDITOR_HEIGHT = 680
SCREENSHOT_HOTKEY_LABEL = "Ctrl+Alt+S"
CLIPBOARD_DIR = os.path.join(DATA_DIR, "clipboard")
CLIPBOARD_LIMIT = 50
CLIPBOARD_TEXT_MAX = 100000
CLIPBOARD_IMAGE_MAX_BYTES = 12 * 1024 * 1024
CLIPBOARD_IMAGE_MAX_PIXELS = 4096 * 4096
CLIPBOARD_THUMB_SIZE = 48
CLIPBOARD_WIDTH = 520
CLIPBOARD_HEIGHT = 480
CLIPBOARD_PANEL_WIDTH = 400
CLIPBOARD_PANEL_HEIGHT = 540
CLIPBOARD_PANEL_MIN_WIDTH = 320
CLIPBOARD_PANEL_MIN_HEIGHT = 400
CLIPBOARD_PREVIEW_WIDTH = 560
CLIPBOARD_PREVIEW_HEIGHT = 640
CLIPBOARD_SEARCH_DEBOUNCE_MS = 80
CLIPBOARD_HOTKEY_LABEL = "Ctrl+Alt+V"

# Split tareas | notas cuando el monitor es suficientemente ancho
NOTES_SPLIT_MONITOR_MIN = 1366
NOTES_SPLIT_WIDTH = 780
NOTES_SPLIT_HEIGHT = 560
NOTES_SPLIT_TASKS_WIDTH = 320
NOTES_SPLIT_MIN_WIDTH = 640
NOTES_SPLIT_MIN_HEIGHT = 420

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
