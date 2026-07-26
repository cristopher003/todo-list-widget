#!/usr/bin/env bash
# Genera dist/todo-widget_<version>_all.deb listo para Ubuntu/Debian.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

VERSION="$(tr -d '[:space:]' < VERSION)"
PKG_NAME="todo-widget"
ARCH="all"
DEB_NAME="${PKG_NAME}_${VERSION}_${ARCH}.deb"
BUILD_ROOT="$(mktemp -d)"
PKG_ROOT="${BUILD_ROOT}/${PKG_NAME}"
SHARE_DIR="${PKG_ROOT}/usr/share/${PKG_NAME}"
BIN_DIR="${PKG_ROOT}/usr/bin"
APP_DIR="${PKG_ROOT}/usr/share/applications"
DOC_DIR="${PKG_ROOT}/usr/share/doc/${PKG_NAME}"
DEBIAN_DIR="${PKG_ROOT}/DEBIAN"

cleanup() { rm -rf "$BUILD_ROOT"; }
trap cleanup EXIT

echo "=== Construyendo ${DEB_NAME} ==="

mkdir -p "$SHARE_DIR" "$BIN_DIR" "$APP_DIR" "$DOC_DIR" "$DEBIAN_DIR"

# Código de la app (paquete Python)
cp -a todo_widget "$SHARE_DIR/"
# Evitar basura de desarrollo en el paquete
find "$SHARE_DIR" -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true
find "$SHARE_DIR" -type f -name '*.pyc' -delete 2>/dev/null || true

# Launcher en PATH
cat > "${BIN_DIR}/${PKG_NAME}" << 'EOF'
#!/usr/bin/env bash
set -euo pipefail
APP_ROOT="/usr/share/todo-widget"
export PYTHONPATH="${APP_ROOT}${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m todo_widget "$@"
EOF
chmod 755 "${BIN_DIR}/${PKG_NAME}"

# Entrada del menú
cat > "${APP_DIR}/${PKG_NAME}.desktop" << EOF
[Desktop Entry]
Type=Application
Name=TODO Widget
Comment=Widget de escritorio para tareas, notas y Pomodoro
Exec=${PKG_NAME}
Icon=view-list-symbolic
Terminal=false
Categories=Utility;Office;
StartupNotify=false
Keywords=todo;tasks;pomodoro;notes;
EOF
chmod 644 "${APP_DIR}/${PKG_NAME}.desktop"

# Docs
cat > "${DOC_DIR}/copyright" << EOF
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: TODO Widget
Source: https://github.com/cristopher003/todo-list-widget

Files: *
Copyright: Cristopher
License: MIT-like / All rights reserved by author unless otherwise stated
EOF

cp README.md "${DOC_DIR}/README.md"
{
  echo "${PKG_NAME} (${VERSION}) unstable; urgency=medium"
  echo
  echo "  * Empaquetado .deb inicial."
  echo
  echo " -- Cristopher <cristopher003@users.noreply.github.com>  $(date -R)"
} | gzip -9n > "${DOC_DIR}/changelog.gz"

# Control Debian
INSTALLED_SIZE="$(du -sk "$PKG_ROOT" | cut -f1)"
cat > "${DEBIAN_DIR}/control" << EOF
Package: ${PKG_NAME}
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Installed-Size: ${INSTALLED_SIZE}
Depends: python3 (>= 3.8), python3-gi, gir1.2-gtk-3.0, gir1.2-ayatanaappindicator3-0.1
Maintainer: Cristopher <cristopher003@users.noreply.github.com>
Homepage: https://github.com/cristopher003/todo-list-widget
Description: Widget de escritorio para tareas, notas y Pomodoro
 Lista de tareas siempre visible en Linux, con carpetas, prioridades,
 fechas, recordatorios, panel de notas, temas y timer Pomodoro.
 Datos locales en JSON (~/.local/share/todo-widget/).
EOF

cat > "${DEBIAN_DIR}/postinst" << 'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database -q /usr/share/applications || true
fi
EOF
chmod 755 "${DEBIAN_DIR}/postinst"

cat > "${DEBIAN_DIR}/prerm" << 'EOF'
#!/bin/sh
set -e
# Cierra instancias al actualizar/desinstalar
pkill -f '/usr/share/todo-widget' 2>/dev/null || true
pkill -x todo-widget 2>/dev/null || true
exit 0
EOF
chmod 755 "${DEBIAN_DIR}/prerm"

# Permisos razonables
find "$PKG_ROOT" -type d -exec chmod 755 {} +
find "$PKG_ROOT/usr" -type f -exec chmod 644 {} +
chmod 755 "${BIN_DIR}/${PKG_NAME}"
chmod 755 "${DEBIAN_DIR}/postinst" "${DEBIAN_DIR}/prerm"

mkdir -p dist
OUT="${SCRIPT_DIR}/dist/${DEB_NAME}"
rm -f "$OUT"

dpkg-deb --root-owner-group --build "$PKG_ROOT" "$OUT" >/dev/null

echo ""
echo "=== Paquete listo ==="
echo "Archivo: $OUT"
echo "Tamaño:  $(du -h "$OUT" | cut -f1)"
echo ""
echo "Instalar localmente:"
echo "  sudo apt install ./dist/${DEB_NAME}"
echo ""
echo "Verificar:"
echo "  dpkg-deb -I ./dist/${DEB_NAME}"
echo "  todo-widget"
