#!/bin/bash
set -e

echo "=== Instalando TODO Widget ==="

pkill -f "todo-widget" 2>/dev/null || true
pkill -f "todo_widget" 2>/dev/null || true

rm -f "$HOME/.local/bin/todo-widget"
rm -rf "$HOME/.local/share/todo-widget-app"
rm -f "$HOME/.local/share/applications/todo-widget.desktop"
rm -f "$HOME/.config/autostart/todo-widget.desktop"

echo "Instalando dependencias del sistema (se pedira contraseña)..."
sudo apt install -y python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1

INSTALL_DIR="$HOME/.local/share/todo-widget-app"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$INSTALL_DIR"
cp -r "$SCRIPT_DIR/todo_widget" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/todo-widget" "$INSTALL_DIR/"
chmod +x "$INSTALL_DIR/todo-widget"

mkdir -p "$HOME/.local/bin"
ln -sf "$INSTALL_DIR/todo-widget" "$HOME/.local/bin/todo-widget"

DESKTOP_FILE="$HOME/.local/share/applications/todo-widget.desktop"
mkdir -p "$(dirname "$DESKTOP_FILE")"
cat > "$DESKTOP_FILE" << EOF
[Desktop Entry]
Type=Application
Name=TODO Widget
Comment=Desktop TODO list widget
Exec=$INSTALL_DIR/todo-widget
Icon=view-list-symbolic
Terminal=false
Categories=Utility;
StartupNotify=false
EOF

read -p "¿Iniciar automaticamente al encender? (s/n): " autostart
if [ "$autostart" = "s" ] || [ "$autostart" = "S" ]; then
    mkdir -p "$HOME/.config/autostart"
    cp "$DESKTOP_FILE" "$HOME/.config/autostart/todo-widget.desktop"
    echo "Autostart activado."
fi

echo ""
echo "=== Instalacion completada ==="
echo "Ejecuta con: todo-widget"
echo "O busca 'TODO Widget' en el menu de aplicaciones."
