#!/usr/bin/env python3
# Pone o saca el atajo Ctrl+Alt+G de la ruleta en COSMIC (Pop!_OS 24.04), en el mismo archivo que usa
# Configuración -> Teclado -> Atajos personalizados. COSMIC lo lee solo al cambiar: no hace falta reiniciar.
#   atajo_cosmic.py poner <comando>   agrega el atajo (si ya está, no hace nada)
#   atajo_cosmic.py sacar <comando>   saca los atajos que corren ese comando
# Sale con 0 si quedó bien, 2 si Ctrl+Alt+G ya lo usa otra cosa, 3 si no entendió el archivo (no lo toca).
import os
import re
import sys
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
ARCHIVO = CONFIG / "cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom"
DEFAULTS = Path("/usr/share/cosmic/com.system76.CosmicSettings.Shortcuts/v1/defaults")


def entradas(texto):
    """Separa el mapa { (atajo): Acción, ... } en sus entradas, respetando paréntesis y comillas."""
    texto = texto.strip()
    if not texto:
        return []
    if not (texto.startswith("{") and texto.endswith("}")):
        raise ValueError("no es un mapa")
    partes, actual, nivel, comillas, escape = [], "", 0, False, False
    for ch in texto[1:-1]:
        if comillas:
            actual += ch
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                comillas = False
            continue
        if ch == '"':
            comillas = True
        elif ch in "([{":
            nivel += 1
        elif ch in ")]}":
            nivel -= 1
            if nivel < 0:
                raise ValueError("paréntesis de más")
        if ch == "," and nivel == 0:
            partes.append(actual.strip())
            actual = ""
        else:
            actual += ch
    if nivel or comillas:
        raise ValueError("paréntesis o comillas sin cerrar")
    if actual.strip():
        partes.append(actual.strip())
    return partes


def es_ctrl_alt_g(entrada):
    m = re.match(r'\(\s*modifiers:\s*\[([^\]]*)\]\s*,\s*key:\s*"([^"]*)"', entrada)
    if not m:
        return False
    mods = {x.strip() for x in m.group(1).split(",") if x.strip()}
    return mods == {"Ctrl", "Alt"} and m.group(2).lower() == "g"


def es_nuestra(entrada, comando):
    return entrada.rstrip().endswith(f'Spawn("{comando}")')


def escribir(partes):
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    nuevo = ARCHIVO.with_name(ARCHIVO.name + ".ruleta-nuevo")
    nuevo.write_text("{\n" + "".join(f"    {p},\n" for p in partes) + "}")
    nuevo.replace(ARCHIVO)   # de una: COSMIC nunca lee un archivo a medio escribir


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("poner", "sacar"):
        sys.exit(__doc__ or "uso: atajo_cosmic.py poner|sacar <comando>")
    accion, comando = sys.argv[1], sys.argv[2]
    try:
        partes = entradas(ARCHIVO.read_text()) if ARCHIVO.exists() else []
    except (OSError, ValueError):
        return 3

    if accion == "sacar":
        quedan = [p for p in partes if not es_nuestra(p, comando)]
        if len(quedan) != len(partes):
            escribir(quedan)
        return 0

    if any(es_nuestra(p, comando) and es_ctrl_alt_g(p) for p in partes):
        return 0   # ya estaba
    otros = [p for p in partes if es_ctrl_alt_g(p)]
    try:
        de_fabrica = [p for p in entradas(DEFAULTS.read_text()) if es_ctrl_alt_g(p)] if DEFAULTS.exists() else []
    except (OSError, ValueError):
        de_fabrica = []
    if otros or de_fabrica:
        return 2
    partes.append('(\n        modifiers: [\n            Ctrl,\n            Alt,\n        ],\n        key: "g",\n'
                  f'        description: Some("Ruleta"),\n    ): Spawn("{comando}")')
    escribir(partes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
