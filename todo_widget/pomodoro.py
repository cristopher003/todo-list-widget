"""Pomodoro timer logic."""

from gi.repository import GLib

from .constants import POMODORO_WORK, POMODORO_BREAK, POMODORO_LONG_BREAK


class PomodoroTimer:
    def __init__(self, on_tick, on_finish):
        self.on_tick = on_tick
        self.on_finish = on_finish
        self.remaining = 0
        self.is_work = True
        self.running = False
        self.cycles = 0
        self._timer_id = None

    def start_work(self):
        self.remaining = POMODORO_WORK
        self.is_work = True
        self.running = True
        self._schedule()

    def start_break(self):
        self.cycles += 1
        self.remaining = POMODORO_LONG_BREAK if self.cycles % 4 == 0 else POMODORO_BREAK
        self.is_work = False
        self.running = True
        self._schedule()

    def stop(self):
        self.running = False
        if self._timer_id:
            GLib.source_remove(self._timer_id)
            self._timer_id = None

    def reset(self):
        self.stop()
        self.remaining = 0
        self.cycles = 0

    def _schedule(self):
        if self._timer_id:
            GLib.source_remove(self._timer_id)
        self._timer_id = GLib.timeout_add(1000, self._tick)

    def _tick(self):
        if not self.running:
            return False
        self.remaining -= 1
        self.on_tick()
        if self.remaining <= 0:
            self.running = False
            self.on_finish()
            return False
        return True

    def format_time(self):
        m, s = divmod(max(0, self.remaining), 60)
        return f"{m:02d}:{s:02d}"
