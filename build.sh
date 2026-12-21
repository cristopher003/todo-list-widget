#!/bin/bash
# Build script for TODO Widget
# Empaqueta el paquete comprimido+codificado (no legible) en un .tar.gz
# Compatible con cualquier Linux con Python 3

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Empaquetando TODO Widget ==="

# Clean previous builds
rm -rf dist/

DIST_DIR="dist/todo-widget-package"
mkdir -p "$DIST_DIR"

# Encode all .py files into non-readable versions
encode_file() {
    local src="$1"
    local dst="$2"
    python3 -c "
import zlib, base64
with open('$src', 'rb') as f:
    data = f.read()
encoded = base64.b85encode(zlib.compress(data, 9)).decode()
with open('$dst', 'w') as f:
    f.write('import zlib,base64;exec(zlib.decompress(base64.b85decode(\"')
    f.write(encoded)
    f.write('\")))\n')
"
}

# Recreate package structure in dist
mkdir -p "$DIST_DIR/todo_widget/components"

# Encode each module
for f in todo_widget/__init__.py todo_widget/constants.py todo_widget/models.py \
         todo_widget/persistence.py todo_widget/themes.py todo_widget/notify.py \
         todo_widget/pomodoro.py todo_widget/window.py todo_widget/tray.py \
         todo_widget/sound.py todo_widget/notification_scheduler.py \
         todo_widget/visual_effects.py todo_widget/fab.py \
         todo_widget/file_index.py todo_widget/search_window.py \
         todo_widget/hotkey.py todo_widget/ipc.py \
         todo_widget/screenshot.py todo_widget/screenshot_editor.py \
         todo_widget/clipboard_store.py todo_widget/clipboard_history.py; do
    echo "  Codificando $f..."
    encode_file "$f" "$DIST_DIR/$f"
done

for f in todo_widget/components/__init__.py todo_widget/components/header.py \
         todo_widget/components/filter_bar.py todo_widget/components/pomodoro_bar.py \
         todo_widget/components/task_entry.py todo_widget/components/task_list.py \
         todo_widget/components/folder_bar.py \
         todo_widget/components/notification_settings.py \
         todo_widget/components/task_reminder_popover.py \
         todo_widget/components/notes_panel.py; do
    echo "  Codificando $f..."
    encode_file "$f" "$DIST_DIR/$f"
done

# __main__.py needs special handling (must be executable)
echo "  Codificando todo_widget/__main__.py..."
python3 -c "
import zlib, base64
with open('todo_widget/__main__.py', 'rb') as f:
    data = f.read()
encoded = base64.b85encode(zlib.compress(data, 9)).decode()
with open('$DIST_DIR/todo_widget/__main__.py', 'w') as f:
    f.write('#!/usr/bin/env python3\n')
    f.write('import zlib,base64;exec(zlib.decompress(base64.b85decode(\"')
    f.write(encoded)
    f.write('\")))\n')
"

# Create launcher script
cat > "$DIST_DIR/todo-widget" << 'LAUNCHER'
#!/bin/bash
SELF="$(readlink -f "$0")"
DIR="$(dirname "$SELF")"
cd "$DIR"
exec python3 -m todo_widget
LAUNCHER
chmod +x "$DIST_DIR/todo-widget"

# Create install script
cat > "$DIST_DIR/instalar.sh" << 'INSTALLER'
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
INSTALLER
chmod +x "$DIST_DIR/instalar.sh"

# Create uninstall script
cat > "$DIST_DIR/desinstalar.sh" << 'UNINSTALLER'
#!/bin/bash
echo "=== Desinstalando TODO Widget ==="

pkill -f "todo-widget" 2>/dev/null || true
pkill -f "todo_widget" 2>/dev/null || true

rm -f "$HOME/.local/bin/todo-widget"
rm -rf "$HOME/.local/share/todo-widget-app"
rm -f "$HOME/.local/share/applications/todo-widget.desktop"
rm -f "$HOME/.config/autostart/todo-widget.desktop"

read -p "¿Borrar tambien tus tareas guardadas? (s/n): " borrar
if [ "$borrar" = "s" ] || [ "$borrar" = "S" ]; then
    rm -rf "$HOME/.local/share/todo-widget"
    echo "Tareas eliminadas."
fi

echo "=== TODO Widget desinstalado ==="
UNINSTALLER
chmod +x "$DIST_DIR/desinstalar.sh"

# Create tar.gz
cd dist
tar czf todo-widget-package.tar.gz todo-widget-package/
cd ..

SIZE=$(du -h dist/todo-widget-package.tar.gz | cut -f1)
echo ""
echo "=== Paquete listo ==="
echo "Archivo: dist/todo-widget-package.tar.gz ($SIZE)"
echo ""
echo "Tu compañero ejecuta:"
echo "  tar xzf todo-widget-package.tar.gz"
echo "  cd todo-widget-package"
echo "  ./instalar.sh"
