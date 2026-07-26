#!/usr/bin/env bash
# Instala TODO Widget SIN clonar el repositorio.
#
# Uso (recomendado):
#   curl -fsSL https://raw.githubusercontent.com/cristopher003/todo-list-widget/master/install-remote.sh | bash
#
# Opciones:
#   INSTALL_METHOD=deb|tarball   (default: deb, con fallback a tarball)
#   VERSION=1.0.0                (opcional; si no, usa latest release / master)
set -euo pipefail

REPO="cristopher003/todo-list-widget"
PKG_NAME="todo-widget"
API="https://api.github.com/repos/${REPO}"
RAW_BASE="https://github.com/${REPO}"
TMP_DIR="$(mktemp -d)"
METHOD="${INSTALL_METHOD:-deb}"

cleanup() { rm -rf "$TMP_DIR"; }
trap cleanup EXIT

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "Falta el comando: $1" >&2
    exit 1
  }
}

need_cmd curl
need_cmd sudo

echo "=== Instalador remoto TODO Widget ==="

install_deb_file() {
  local deb
  deb="$(realpath "$1")"
  echo "Instalando $(basename "$deb")..."
  sudo apt-get update -qq
  sudo apt-get install -y "$deb"
}

try_release_deb() {
  need_cmd python3
  echo "Buscando .deb en GitHub Releases..."
  local json asset_url asset_name
  json="$(curl -fsSL "${API}/releases/latest" 2>/dev/null || true)"
  if [ -z "$json" ] || echo "$json" | grep -q '"message": "Not Found"'; then
    echo "No hay release publicado todavía."
    return 1
  fi

  # Extrae URL del asset .deb
  printf '%s' "$json" > "${TMP_DIR}/release.json"
  if ! read -r asset_url asset_name < <(python3 <<PY
import json, sys
with open("${TMP_DIR}/release.json", encoding="utf-8") as f:
    data = json.load(f)
for a in data.get("assets", []):
    name = a.get("name", "")
    if name.endswith(".deb") and name.startswith("todo-widget_"):
        print(a["browser_download_url"], name)
        sys.exit(0)
sys.exit(1)
PY
); then
    echo "El latest release no incluye un .deb."
    return 1
  fi

  echo "Descargando ${asset_name}..."
  curl -fL --progress-bar -o "${TMP_DIR}/${asset_name}" "$asset_url"
  (
    cd "$TMP_DIR"
    install_deb_file "$asset_name"
  )
  return 0
}

try_tarball_user_install() {
  need_cmd tar
  local ref="${VERSION:-master}"
  # Si VERSION parece semver, usar tag; si no, branch
  local url
  if [[ "${ref}" =~ ^[0-9]+\.[0-9]+ ]]; then
    url="${RAW_BASE}/archive/refs/tags/v${ref}.tar.gz"
    # fallback sin v
    if ! curl -fsI "$url" >/dev/null 2>&1; then
      url="${RAW_BASE}/archive/refs/tags/${ref}.tar.gz"
    fi
  else
    url="${RAW_BASE}/archive/refs/heads/${ref}.tar.gz"
  fi

  echo "Descargando código (${ref}) sin git clone..."
  curl -fL --progress-bar -o "${TMP_DIR}/src.tar.gz" "$url"
  tar -xzf "${TMP_DIR}/src.tar.gz" -C "$TMP_DIR"
  local src
  src="$(find "$TMP_DIR" -maxdepth 1 -type d -name 'todo-list-widget-*' | head -n1)"
  if [ -z "$src" ]; then
    echo "No se pudo extraer el código fuente." >&2
    exit 1
  fi

  # Preferir .deb local si el tarball trae build-deb.sh y dpkg-deb
  if [ -x "${src}/build-deb.sh" ] && command -v dpkg-deb >/dev/null 2>&1 && command -v fakeroot >/dev/null 2>&1; then
    echo "Generando .deb desde el tarball..."
    (
      cd "$src"
      ./build-deb.sh
      deb="$(ls dist/todo-widget_*.deb | head -n1)"
      install_deb_file "$deb"
    )
  else
    echo "Instalando en el usuario con install.sh..."
    (
      cd "$src"
      chmod +x install.sh
      # Autostart no interactivo
      printf 'n\n' | ./install.sh
    )
  fi
}

case "$METHOD" in
  deb)
    if ! try_release_deb; then
      echo "Fallback: instalación desde tarball..."
      try_tarball_user_install
    fi
    ;;
  tarball)
    try_tarball_user_install
    ;;
  *)
    echo "INSTALL_METHOD inválido: $METHOD (usa deb o tarball)" >&2
    exit 1
    ;;
esac

echo ""
echo "=== Listo ==="
if command -v todo-widget >/dev/null 2>&1; then
  echo "Ejecuta: todo-widget"
elif [ -x "$HOME/.local/share/todo-widget-app/todo_widget.py" ]; then
  echo "Ejecuta: python3 $HOME/.local/share/todo-widget-app/todo_widget.py"
else
  echo "Busca 'TODO Widget' en el menú de aplicaciones."
fi
