"""6.2 Unit tests for is_today_task helper."""

from datetime import date, timedelta
import pytest
from todo_widget.models import Task
from todo_widget.components.task_list import is_today_task


def _task(due):
    """Helper to create a Task with a given due value."""
    return Task(text="test", due=due)


def test_is_today_task_today():
    """Task due today returns True."""
    t = _task(date.today().isoformat())
    assert is_today_task(t) is True


def test_is_today_task_past():
    """Task due in the past (yesterday, last week) returns True — it's overdue."""
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    last_week = (date.today() - timedelta(days=7)).isoformat()
    assert is_today_task(_task(yesterday)) is True
    assert is_today_task(_task(last_week)) is True


def test_is_today_task_future():
    """Task due tomorrow or later returns False."""
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    next_week = (date.today() + timedelta(days=7)).isoformat()
    assert is_today_task(_task(tomorrow)) is False
    assert is_today_task(_task(next_week)) is False


def test_is_today_task_none():
    """Task with no due date returns False."""
    assert is_today_task(_task(None)) is False


def test_is_today_task_malformed_string():
    """Task with malformed due string returns False (no crash)."""
    assert is_today_task(_task("not-a-date")) is False
    assert is_today_task(_task("")) is False
    assert is_today_task(_task("32/13/2024")) is False


def test_is_today_task_with_real_task_object():
    """is_today_task works on a real Task dataclass."""
    task = Task(text="Due now", due=date.today().isoformat())
    assert is_today_task(task) is True

    task_no_due = Task(text="No due")
    assert is_today_task(task_no_due) is False
