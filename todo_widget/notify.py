"""Desktop notification helper."""

import subprocess


def notify(title: str, body: str, urgency: str = "critical"):
    try:
        subprocess.Popen(
            ["notify-send", "-u", urgency, "-i", "alarm-timer", title, body],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        pass


def notify_summary(pending: int, overdue: int, due_today: int):
    parts = []
    if overdue:
        parts.append(f"{overdue} vencida{'s' if overdue != 1 else ''}")
    if due_today:
        parts.append(f"{due_today} para hoy")
    if pending:
        parts.append(f"{pending} pendiente{'s' if pending != 1 else ''}")
    if parts:
        notify("TODO - Resumen", ", ".join(parts), urgency="normal")
