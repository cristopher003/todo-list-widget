"""Notification scheduler — checks tasks periodically via GLib timers."""

from datetime import datetime, date, timedelta

from gi.repository import GLib

from .constants import DEFAULT_NOTIFICATION_CONFIG
from .notify import notify, notify_summary
from .sound import play_sound


class NotificationScheduler:
    def __init__(self, task_store, config_store, visual_fn=None):
        self._tasks = task_store
        self._config = config_store
        self._visual_fn = visual_fn
        self._check_source = None
        self._periodic_source = None
        self._morning_source = None

    def _get_notif_config(self):
        stored = self._config.get("notifications", {})
        cfg = dict(DEFAULT_NOTIFICATION_CONFIG)
        cfg.update(stored)
        return cfg

    # --- Lifecycle ---

    def start(self):
        self._check_source = GLib.timeout_add_seconds(60, self._check_cycle)
        self._setup_periodic()
        self._setup_morning()
        GLib.timeout_add_seconds(5, self._check_cycle)

    def stop(self):
        for attr in ("_check_source", "_periodic_source", "_morning_source"):
            src = getattr(self, attr, None)
            if src is not None:
                GLib.source_remove(src)
                setattr(self, attr, None)

    def reconfigure(self):
        if self._periodic_source is not None:
            GLib.source_remove(self._periodic_source)
            self._periodic_source = None
        if self._morning_source is not None:
            GLib.source_remove(self._morning_source)
            self._morning_source = None
        self._setup_periodic()
        self._setup_morning()

    # --- Timer setup ---

    def _setup_periodic(self):
        cfg = self._get_notif_config()
        if cfg["enabled"] and cfg["periodic_enabled"]:
            interval = max(1, cfg["periodic_interval_minutes"]) * 60
            self._periodic_source = GLib.timeout_add_seconds(
                interval, self._periodic_summary,
            )

    def _setup_morning(self):
        cfg = self._get_notif_config()
        if not (cfg["enabled"] and cfg["morning_enabled"]):
            return
        try:
            h, m = map(int, cfg["morning_time"].split(":"))
        except (ValueError, AttributeError):
            h, m = 9, 0
        now = datetime.now()
        target = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        delay_sec = int((target - now).total_seconds())
        self._morning_source = GLib.timeout_add_seconds(
            delay_sec, self._morning_summary,
        )

    # --- Check cycle (runs every minute) ---

    def _check_cycle(self):
        cfg = self._get_notif_config()
        if not cfg["enabled"] or not cfg["upcoming_enabled"]:
            return True

        now = datetime.now()
        thresholds = sorted(cfg.get("upcoming_minutes", [60, 1440]))
        changed = False

        for task in self._tasks.tasks:
            if task.done or not task.due:
                continue
            try:
                due_dt = datetime.fromisoformat(task.due + "T09:00:00")
            except (ValueError, TypeError):
                continue
            if due_dt < now:
                continue

            minutes_left = (due_dt - now).total_seconds() / 60

            # Check global thresholds
            for threshold in thresholds:
                if minutes_left <= threshold:
                    if self._should_notify(task, threshold, now):
                        self._fire_task_notification(task, threshold, cfg)
                        task.last_notified = now.isoformat()
                        changed = True
                    break

            # Check per-task reminders
            if task.reminders:
                for reminder in task.reminders:
                    if reminder.get("fired"):
                        continue
                    mins = reminder.get("minutes_before", 60)
                    if minutes_left <= mins:
                        self._fire_task_notification(task, mins, cfg)
                        reminder["fired"] = True
                        task.last_notified = now.isoformat()
                        changed = True

        if changed:
            self._tasks.save()

        return True

    def _should_notify(self, task, threshold_minutes, now):
        if not task.last_notified:
            return True
        try:
            last = datetime.fromisoformat(task.last_notified)
        except (ValueError, TypeError):
            return True
        cooldown = timedelta(minutes=max(30, threshold_minutes / 2))
        return (now - last) > cooldown

    def _fire_task_notification(self, task, minutes_before, cfg):
        if minutes_before >= 1440:
            time_str = f"{int(minutes_before / 1440)} día(s)"
        elif minutes_before >= 60:
            time_str = f"{int(minutes_before / 60)} hora(s)"
        else:
            time_str = f"{int(minutes_before)} min"

        notify(
            "TODO - Recordatorio",
            f"'{task.text}' vence en {time_str}",
            urgency="normal",
        )

        if cfg.get("sound_enabled"):
            play_sound(cfg.get("sound_name", "dialog-information"))

        if cfg.get("visual_enabled") and self._visual_fn:
            self._visual_fn.pulse_task(task)

    # --- Periodic summary ---

    def _periodic_summary(self):
        cfg = self._get_notif_config()
        if not cfg["enabled"]:
            return True
        self._send_summary(cfg)
        return True

    def _morning_summary(self):
        cfg = self._get_notif_config()
        if cfg["enabled"]:
            self._send_summary(cfg)
        self._setup_morning()
        return False

    def _send_summary(self, cfg):
        today = date.today().isoformat()
        tasks = [t for t in self._tasks.tasks if not t.done]
        overdue = sum(1 for t in tasks if t.due and t.due < today)
        due_today = sum(1 for t in tasks if t.due == today)
        pending = len(tasks)

        if pending > 0:
            notify_summary(pending, overdue, due_today)
            if cfg.get("sound_enabled"):
                play_sound(cfg.get("sound_name", "dialog-information"))
