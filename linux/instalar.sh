#!/usr/bin/env bash
# Instala la ruleta en Linux (Bazzite, Pop!_OS) para tu usuario, sin tocar el sistema:
#   ~/.local/share/ruleta/   el programa y su propio Python con PySide6 (Qt)
#   ~/.local/bin/ruleta      el comando que abre o cierra la ruleta
#   ~/.local/share/applications/ruleta.desktop   para que aparezca en el menú de aplicaciones
#   ~/.config/autostart/ruleta.desktop           para que arranque sola (escondida) al iniciar sesión
#   Atajo Ctrl+Alt+G: en GNOME y COSMIC (Pop!_OS 24.04) se configura solo; en KDE (Bazzite) te dice cómo hacerlo.
# Se puede volver a correr para actualizar. Para desinstalar: ./instalar.sh --desinstalar
set -euo pipefail

ORIGEN="$(cd "$(dirname "$0")" && pwd)"
DESTINO="${XDG_DATA_HOME:-$HOME/.local/share}/ruleta"
COMANDO="$HOME/.local/bin/ruleta"
ESCRITORIO="${XDG_DATA_HOME:-$HOME/.local/share}/applications/ruleta.desktop"
AUTOARRANQUE="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/ruleta.desktop"
GNOME_RUTA="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/ruleta/"

if [ "${1:-}" = "--desinstalar" ]; then
    if [ -x "$COMANDO" ]; then "$COMANDO" --salir || true; fi   # la que está corriendo de fondo
    rm -rf "$DESTINO" "$COMANDO" "$ESCRITORIO" "$AUTOARRANQUE"
    python3 "$ORIGEN/atajo_cosmic.py" sacar "$COMANDO" || true   # COSMIC (si no hay nada, no hace nada)
    if command -v gsettings >/dev/null && gsettings list-keys org.gnome.settings-daemon.plugins.media-keys >/dev/null 2>&1; then
        actuales="$(gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings)"
        nuevos="$(python3 -c 'import ast,sys; l=[x for x in ast.literal_eval(sys.argv[1].replace("@as ","")) if x!=sys.argv[2]]; print(l)' "$actuales" "$GNOME_RUTA")"
        gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "$nuevos"
    fi
    echo "Desinstalada. Tu lista de accesos quedó en ~/.config/ruleta/extras.txt (borrala si no la querés)."
    exit 0
fi

command -v python3 >/dev/null || { echo "ERROR: falta python3."; exit 1; }

echo "==> Copiando la ruleta a $DESTINO"
mkdir -p "$DESTINO" "$(dirname "$COMANDO")" "$(dirname "$ESCRITORIO")" "$(dirname "$AUTOARRANQUE")"
cp "$ORIGEN/ruleta.py" "$ORIGEN/editor.py" "$DESTINO/"

if [ ! -x "$DESTINO/venv/bin/python" ]; then
    echo "==> Creando un Python propio para la ruleta (no toca el del sistema)"
    if ! python3 -m venv "$DESTINO/venv" >/dev/null 2>&1; then
        # Pop!_OS / Ubuntu no traen 'ensurepip' de fábrica: se crea el entorno sin pip y se instala pip
        # con su instalador oficial (bootstrap.pypa.io), así no hace falta sudo.
        rm -rf "$DESTINO/venv"
        python3 -m venv --without-pip "$DESTINO/venv"
        echo "==> Instalando pip en ese Python (instalador oficial de pip)"
        if command -v curl >/dev/null; then
            curl -fsSL https://bootstrap.pypa.io/get-pip.py -o "$DESTINO/get-pip.py"
        else
            wget -qO "$DESTINO/get-pip.py" https://bootstrap.pypa.io/get-pip.py
        fi
        "$DESTINO/venv/bin/python" "$DESTINO/get-pip.py" --quiet
        rm -f "$DESTINO/get-pip.py"
    fi
fi
echo "==> Instalando PySide6 (Qt para Python). La primera vez baja unos 200 MB."
"$DESTINO/venv/bin/python" -m pip install --quiet --upgrade pip PySide6

cat > "$COMANDO" <<EOF
#!/bin/sh
exec "$DESTINO/venv/bin/python" "$DESTINO/ruleta.py" "\$@"
EOF
chmod +x "$COMANDO"

cat > "$ESCRITORIO" <<EOF
[Desktop Entry]
Type=Application
Name=Ruleta
Comment=Abrir juegos y accesos con una ruleta
Exec=$COMANDO
Icon=input-gaming
Terminal=false
Categories=Game;Utility;
EOF

cat > "$AUTOARRANQUE" <<EOF
[Desktop Entry]
Type=Application
Name=Ruleta
Comment=Queda de fondo esperando Ctrl+Alt+G
Exec=$COMANDO --fondo
Icon=input-gaming
Terminal=false
NoDisplay=true
EOF

echo "==> Probando que arranque (sin mostrar nada)"
"$COMANDO" --listar

echo "==> Dejándola corriendo de fondo (y arranca sola cada vez que iniciás sesión)"
"$COMANDO" --salir   # si había una versión anterior corriendo, termina para que cargue la nueva
setsid "$COMANDO" --fondo </dev/null >/dev/null 2>&1 &

escritorio="${XDG_CURRENT_DESKTOP:-}"
echo
if [[ "$escritorio" == *GNOME* ]] && command -v gsettings >/dev/null; then
    clave=org.gnome.settings-daemon.plugins.media-keys
    actuales="$(gsettings get $clave custom-keybindings)"
    nuevos="$(python3 -c 'import ast,sys; l=ast.literal_eval(sys.argv[1].replace("@as ","")); l+=[sys.argv[2]] if sys.argv[2] not in l else []; print(l)' "$actuales" "$GNOME_RUTA")"
    gsettings set $clave custom-keybindings "$nuevos"
    gsettings set "$clave.custom-keybinding:$GNOME_RUTA" name 'Ruleta'
    gsettings set "$clave.custom-keybinding:$GNOME_RUTA" command "$COMANDO"
    gsettings set "$clave.custom-keybinding:$GNOME_RUTA" binding '<Control><Alt>g'
    echo "Listo. Apretá Ctrl+Alt+G."
elif [[ "$escritorio" == *KDE* ]]; then
    echo "Falta un paso (KDE no deja configurar atajos desde un script de forma segura):"
    echo "  1. Abrí Configuración del sistema -> Teclado -> Atajos de teclado."
    echo "  2. Tocá 'Añadir nuevo' -> 'Aplicación' y elegí 'Ruleta'."
    echo "  3. Asignale Ctrl+Alt+G y aplicá."
elif [[ "$escritorio" == *COSMIC* ]]; then
    estado=0
    python3 "$ORIGEN/atajo_cosmic.py" poner "$COMANDO" || estado=$?
    if [ "$estado" = 0 ]; then
        echo "Listo. Apretá Ctrl+Alt+G."
    else
        if [ "$estado" = 2 ]; then
            echo "Ctrl+Alt+G ya lo usa otro atajo, así que no lo toqué. Elegí otra tecla:"
        else
            echo "No pude agregar el atajo solo. Falta un paso:"
        fi
        echo "  1. Abrí Configuración -> Teclado -> Atajos de teclado -> Atajos personalizados."
        echo "  2. Agregá uno con el comando:   $COMANDO"
        echo "  3. Asignale Ctrl+Alt+G (u otra tecla libre)."
    fi
else
    echo "No reconocí el escritorio ('$escritorio'). Creá un atajo de teclado Ctrl+Alt+G que ejecute:"
    echo "  $COMANDO"
fi
echo
echo "Para crear o cambiar accesos y combos: en la ruleta, Combos (o Accesos) -> Crear o editar."
