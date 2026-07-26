#!/usr/bin/env bash
# Valida el .deb sin necesidad de instalarlo en el sistema (sin sudo).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

VERSION="$(tr -d '[:space:]' < VERSION)"
DEB="dist/todo-widget_${VERSION}_all.deb"

if [ ! -f "$DEB" ]; then
  echo "No existe $DEB — ejecutando build-deb.sh..."
  ./build-deb.sh
fi

ROOT="$(mktemp -d)"
trap 'rm -rf "$ROOT"' EXIT

echo "=== test-deb: inspección ==="
dpkg-deb -I "$DEB" | grep -E 'Package:|Version:|Depends:|Architecture:'
dpkg-deb -c "$DEB" | grep -E 'usr/bin/todo-widget|todo_widget/__main__|applications/todo-widget.desktop' >/dev/null

echo "=== test-deb: extracción ==="
dpkg-deb -x "$DEB" "$ROOT"
test -x "$ROOT/usr/bin/todo-widget"
test -f "$ROOT/usr/share/applications/todo-widget.desktop"
grep -q '^Exec=todo-widget' "$ROOT/usr/share/applications/todo-widget.desktop"

echo "=== test-deb: imports Python ==="
PYTHONPATH="$ROOT/usr/share/todo-widget" python3 <<'PY'
from todo_widget.models import Task, parse_due
from todo_widget.persistence import TaskStore, NoteStore
from todo_widget.constants import DEFAULT_FOLDER, POMODORO_WORK
from todo_widget.pomodoro import PomodoroTimer

assert DEFAULT_FOLDER == "General"
assert POMODORO_WORK == 25 * 60
t = Task(text="deb-test", priority="high")
assert t.to_dict()["priority"] == "high"
assert parse_due("hoy") is not None
print("python-ok")
PY

echo "=== test-deb: launcher ==="
grep -q 'PYTHONPATH' "$ROOT/usr/bin/todo-widget"
grep -q 'python3 -m todo_widget' "$ROOT/usr/bin/todo-widget"

echo ""
echo "OK — paquete válido: $DEB"
echo "Para instalar en el sistema:"
echo "  sudo apt install ./$DEB"
