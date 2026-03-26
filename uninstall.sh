#!/bin/bash
# Desinstalar TODO Widget
echo "=== Desinstalando TODO Widget ==="

rm -f "$HOME/.local/bin/todo-widget"
rm -rf "$HOME/.local/share/todo-widget-app"
rm -f "$HOME/.local/share/applications/todo-widget.desktop"
rm -f "$HOME/.config/autostart/todo-widget.desktop"

read -p "¿Borrar tambien tus tareas guardadas? (s/n): " borrar
if [ "$borrar" = "s" ] || [ "$borrar" = "S" ]; then
    rm -rf "$HOME/.local/share/todo-widget"
    echo "Tareas eliminadas."
fi

pkill -f "todo_widget" 2>/dev/null
pkill -f "todo-widget" 2>/dev/null

echo "=== TODO Widget desinstalado ==="
