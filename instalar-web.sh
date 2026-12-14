#!/usr/bin/env bash
# Instalación de una línea en Linux (pegar en una terminal):
#   curl -fsSL https://raw.githubusercontent.com/Kameth11/ruleta/main/instalar-web.sh | bash
# Baja la última versión de GitHub y corre linux/instalar.sh. Sirve también para actualizar.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL https://codeload.github.com/Kameth11/ruleta/tar.gz/refs/heads/main | tar xz -C "$tmp"
bash "$tmp/ruleta-main/linux/instalar.sh" "$@" </dev/null
