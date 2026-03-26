#!/bin/bash
# Installer for TODO Widget
# Instala dependencias, copia el script y crea acceso directo

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INSTALL_DIR="$HOME/.local/share/todo-widget-app"
DESKTOP_FILE="$HOME/.local/share/applications/todo-widget.desktop"
AUTOSTART_FILE="$HOME/.config/autostart/todo-widget.desktop"

echo "=== Instalando TODO Widget ==="

# Kill previous instance if running
pkill -f "todo_widget" 2>/dev/null || true
pkill -f "todo-widget" 2>/dev/null || true

# Remove previous installation
rm -f "$HOME/.local/bin/todo-widget"
rm -rf "$INSTALL_DIR"
rm -f "$DESKTOP_FILE"
rm -f "$AUTOSTART_FILE"

echo "Instalacion anterior limpiada."

# Install system dependencies
echo "Instalando dependencias del sistema..."
if sudo -n true 2>/dev/null; then
    sudo apt install -y python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1
else
    echo "No se pudo ejecutar sudo automaticamente."
    echo "Si el widget no abre, ejecuta manualmente:"
    echo "  sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1"
fi

# Create install directory and copy package
mkdir -p "$INSTALL_DIR"
cp -r "$SCRIPT_DIR/todo_widget" "$INSTALL_DIR/todo_widget"
cp "$SCRIPT_DIR/todo_widget.py" "$INSTALL_DIR/todo_widget.py"
chmod +x "$INSTALL_DIR/todo_widget.py"

# Create .desktop file
mkdir -p "$(dirname "$DESKTOP_FILE")"
cat > "$DESKTOP_FILE" << EOF
[Desktop Entry]
Type=Application
Name=TODO Widget
Comment=Desktop TODO list widget
Exec=python3 -m todo_widget
Path=$INSTALL_DIR
Icon=view-list-symbolic
Terminal=false
Categories=Utility;
StartupNotify=false
EOF

# Ask about autostart
read -p "¿Iniciar automaticamente al encender? (s/n): " autostart
if [ "$autostart" = "s" ] || [ "$autostart" = "S" ]; then
    mkdir -p "$HOME/.config/autostart"
    cp "$DESKTOP_FILE" "$AUTOSTART_FILE"
    echo "Autostart activado."
fi

echo ""
echo "=== Instalacion completada ==="
echo "Puedes iniciar con: python3 $INSTALL_DIR/todo_widget.py"
echo "O busca 'TODO Widget' en el menu de aplicaciones."
