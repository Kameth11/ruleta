#!/usr/bin/env python3
# Ruleta estilo menú de compra del CS para Linux (Bazzite, Pop!_OS): juegos de Steam y de Heroic (Epic),
# accesos y combos propios (~/.config/ruleta/extras.txt), lo último que abriste (Recientes) y volumen.
# Aparece en el medio de la pantalla.
# Queda corriendo de fondo (arranca sola con la sesión) y el atajo Ctrl+Alt+G la muestra o la esconde al instante:
# el atajo corre este script, que solo le avisa por un socket a la que ya está corriendo (sin cargar Qt).
# Si no hay ninguna corriendo, ese mismo proceso pasa a ser la de fondo y la muestra.
# Uso: mové el mouse hacia una porción y hacé clic (cuenta la dirección, no hace falta estar justo encima).
# 1-9 elige por número. Esc o clic derecho: vuelve un nivel o, en las categorías, la cierra.
# Volumen muestra "General" y cada aplicación con el audio abierto; adentro: bajar, silenciar, subir.
# Elegir eso no cierra la ruleta: podés bajar o subir varias veces seguidas.
# Los accesos y combos se crean y editan con una ventana (editor.py): Accesos o Combos -> "Crear o editar".
# --listar: muestra lo que encontró.  --captura <png>: guarda imágenes de prueba y sale.
# --fondo: arranca escondida, esperando el atajo (lo usa el inicio automático).  --salir: termina la de fondo.

import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import socket
from pathlib import Path

HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / "ruleta"
DATA = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local" / "share")
# En Linux, Steam instala Proton y sus "runtimes" como si fueran juegos: no se muestran.
NO_SON_JUEGOS = re.compile(r"^(Proton|Steam Linux Runtime|Steamworks Common)", re.I)
PORTADAS = ("library_600x900.jpg", "library_capsule.jpg", "library_header.jpg", "library_hero.jpg")
RO, RI = 300, 105  # radio de afuera de la ruleta y del círculo del centro
# Por acá el atajo le avisa a la ruleta que está corriendo de fondo.
SOCKET = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/ruleta-{os.getuid()}") / "ruleta.sock"


def avisar(mensaje):
    """Le manda el mensaje a la ruleta de fondo. False si no hay ninguna corriendo."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            s.connect(str(SOCKET))
            s.sendall(mensaje)
        return True
    except OSError:
        return False

EXTRAS_EJEMPLO = """\
# Accesos extra de la ruleta (categoría "Accesos"), en este orden.
# Una línea por cosa:   Nombre | qué abrir | ícono (opcional)
#   "qué abrir": una página web, una carpeta, un link (discord://) o un comando (por ejemplo: flatpak run com.discordapp.Discord).
#   "ícono": la ruta de una imagen, o el nombre de un ícono del sistema (web-browser, folder-download, discord...).
# La forma fácil de cambiar esto es desde la ruleta: Accesos o Combos -> "Crear o editar".
# Un programa instalado también se puede poner como app:identificador (así lo guarda esa ventana).
# Las líneas que empiezan con # no se leen. Los cambios se ven la próxima vez que abrís la ruleta.

#
# Combos (categoría "Combos"): varias cosas de una, en orden, separadas por +
#   Nombre | combo: paso + paso + ... | ícono (opcional)
#   Un paso es el nombre de algo de la ruleta (un acceso o un juego), o "App 30%" para dejar
#   esa aplicación en 30 % de volumen (solo si ya tiene el audio abierto). Ejemplo:
# Jugar CS2 | combo: Discord + Counter-Strike 2 + Firefox 30% | discord

YouTube | https://www.youtube.com | web-browser
Descargas | {descargas} | folder-download
Discord | discord:// | discord
"""


class Item:
    def __init__(self, nombre, abrir=None, imagen=None, hijos=None, volumen=None, app=None, mezclador=False, pasos=None,
                 linea=None, editar=False):
        self.linea = linea          # la línea de extras.txt de donde salió
        self.editar = editar        # abre la ventana para crear o editar accesos y combos
        self.pasos = pasos          # si está, es un combo: cada paso se hace en orden
        self.nombre = nombre
        self.abrir = abrir          # qué se abre al elegirlo
        self.imagen = imagen        # ruta de imagen, o nombres de íconos del sistema separados por coma
        self.hijos = hijos          # si tiene, es una categoría: elegirla muestra su ruleta
        self.volumen = volumen      # "bajar" | "subir" | "silenciar"
        self.app = app              # si está, el volumen es de esa aplicación y no el general
        self.mezclador = mezclador  # Volumen: sus hijos se arman al abrirla (las apps que suenan en ese momento)


def portada_steam(raiz, appid):
    cache = raiz / "appcache" / "librarycache"
    for n in PORTADAS:  # Steam no guarda siempre la misma imagen: se usa la primera que haya
        if (cache / f"{appid}_{n}").is_file():  # formato viejo
            return str(cache / f"{appid}_{n}")
        encontrada = next((cache / appid).rglob(n), None) if (cache / appid).is_dir() else None
        if encontrada:
            return str(encontrada)
    return None


def juegos_steam():
    candidatos = [DATA / "Steam", HOME / ".steam" / "steam",
                  HOME / ".var/app/com.valvesoftware.Steam/.local/share/Steam"]  # normal y Flatpak
    juegos, vistas = {}, set()
    for raiz in candidatos:
        if not (raiz / "steamapps").is_dir() or raiz.resolve() in vistas:
            continue
        vistas.add(raiz.resolve())
        bibliotecas = [raiz]
        vdf = raiz / "steamapps" / "libraryfolders.vdf"
        if vdf.is_file():
            bibliotecas += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"(.+?)"', vdf.read_text(errors="ignore"))]
        for biblioteca in bibliotecas:
            carpeta = biblioteca / "steamapps"
            if not carpeta.is_dir():
                continue
            for manifiesto in carpeta.glob("appmanifest_*.acf"):
                t = manifiesto.read_text(errors="ignore")
                appid = re.search(r'"appid"\s+"(\d+)"', t)
                nombre = re.search(r'"name"\s+"([^"]+)"', t)
                if appid and nombre and not NO_SON_JUEGOS.match(nombre.group(1)):
                    juegos[appid.group(1)] = Item(nombre.group(1), abrir=f"steam://rungameid/{appid.group(1)}",
                                                  imagen=portada_steam(raiz, appid.group(1)))
    return sorted(juegos.values(), key=lambda j: j.nombre.lower())


def juegos_heroic():
    juegos = {}
    for base in (HOME / ".config/heroic", HOME / ".var/app/com.heroicgameslauncher.hgl/config/heroic"):  # normal y Flatpak
        archivo = base / "legendaryConfig/legendary/installed.json"
        try:
            datos = json.loads(archivo.read_text())
        except (OSError, ValueError):
            continue
        for app, j in datos.items():
            if not j.get("is_dlc"):
                juegos[app] = Item(j.get("title", app), abrir=f"heroic://launch?appName={app}&runner=legendary")
    return sorted(juegos.values(), key=lambda j: j.nombre.lower())


def carpeta_descargas():
    try:
        r = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=2)
        if r.stdout.strip() and Path(r.stdout.strip()) != HOME:  # sin configurar, devuelve la carpeta personal
            return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return str(HOME / "Downloads")


def extras():
    archivo = CONFIG / "extras.txt"
    if not archivo.exists():
        CONFIG.mkdir(parents=True, exist_ok=True)
        archivo.write_text(EXTRAS_EJEMPLO.format(descargas=carpeta_descargas()), encoding="utf-8")
    items = []
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue
        c = [x.strip() for x in linea.split("|")]
        if len(c) >= 2 and c[0] and c[1]:
            combo = re.match(r"combo:\s*(.+)$", c[1], re.I)
            pasos = separar_pasos(combo.group(1)) if combo else None
            items.append(Item(c[0], abrir=c[1], imagen=c[2] if len(c) >= 3 and c[2] else None, pasos=pasos,
                              linea=linea))
    return items


def apps_instaladas():
    """Los programas del menú de aplicaciones: {"app:identificador": Item}. Item.busqueda: texto para buscarlos."""
    carpetas = [DATA] + [Path(x) for x in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if x]
    carpetas += [DATA / "flatpak/exports/share", Path("/var/lib/flatpak/exports/share"), Path("/var/lib/snapd/desktop")]
    idioma = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "").split(".")[0]
    idiomas = [f"[{idioma}]", f"[{idioma.split('_')[0]}]", ""]
    escritorios = set((os.environ.get("XDG_CURRENT_DESKTOP") or "").split(":"))
    apps, vistas = {}, set()
    for carpeta in carpetas:
        for archivo in sorted((carpeta / "applications").rglob("*.desktop")):
            ident = str(archivo.relative_to(carpeta / "applications"))[:-len(".desktop")].replace("/", "-")
            if ident in vistas or ident == "ruleta":   # la primera carpeta manda, aunque sea para ocultarlo
                continue
            vistas.add(ident)
            try:
                texto = archivo.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            principal = re.search(r"^\[Desktop Entry\]\s*$(.*?)(?=^\[|\Z)", texto, re.M | re.S)
            d = dict(re.findall(r"^([\w\-\[\]@.]+)[ \t]*=[ \t]*(.*?)[ \t]*$", principal.group(1), re.M)) if principal else {}
            solo = {x for x in d.get("OnlyShowIn", "").split(";") if x}
            if (d.get("Type") != "Application" or not d.get("Exec") or not d.get("Name")
                    or "true" in (d.get("NoDisplay"), d.get("Hidden"), d.get("Terminal"))
                    or (solo and not solo & escritorios) or escritorios & set(filter(None, d.get("NotShowIn", "").split(";")))):
                continue
            nombre = next(d["Name" + i] for i in idiomas if d.get("Name" + i))
            item = Item(nombre, abrir=f"app:{ident}", imagen=d.get("Icon"))
            item.comando = d["Exec"]
            item.busqueda = " ".join(d.get(c + i, "") for c in ("Name", "GenericName", "Keywords") for i in idiomas)
            apps[item.abrir] = item
    return apps


def separar_pasos(texto):
    return [x.strip() for x in texto.split("+") if x.strip()]


def guardar_extra(vieja, nueva, paso_viejo=None, paso_nuevo=None):
    """Cambia una línea de extras.txt sin tocar el resto (ni los comentarios). Sin vieja, la agrega; sin nueva, la borra.
    Los combos que usaban paso_viejo pasan a usar paso_nuevo, así cambiarle el nombre a un acceso no los rompe."""
    archivo = (CONFIG / "extras.txt").resolve()
    lineas = archivo.read_text(encoding="utf-8").splitlines()
    if vieja in lineas:
        i = lineas.index(vieja)
        lineas[i:i + 1] = [nueva] if nueva else []
    elif nueva:
        lineas.append(nueva)
    if paso_viejo and paso_nuevo and paso_viejo != paso_nuevo and not set("+|") & set(paso_nuevo):
        for i, linea in enumerate(lineas):
            m = re.match(r"([^#|][^|]*\|\s*combo:\s*)([^|]+?)(\s*(?:\|.*)?)$", linea, re.I)
            if m:
                pasos = separar_pasos(m.group(2))
                if paso_viejo.lower() in [x.lower() for x in pasos]:
                    pasos = [paso_nuevo if x.lower() == paso_viejo.lower() else x for x in pasos]
                    lineas[i] = m.group(1) + " + ".join(pasos) + m.group(3)
    temporal = archivo.with_name(archivo.name + ".nuevo")   # si algo falla a mitad de camino, el original queda sano
    temporal.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    os.replace(temporal, archivo)


RECIENTES = CONFIG / "recientes.txt"


def leer_recientes():
    try:
        return [x for x in RECIENTES.read_text(encoding="utf-8").splitlines() if x]
    except OSError:
        return []


def guardar_reciente(abrir):
    """Lo último que abriste primero, sin repetir, hasta 8."""
    lista = [abrir] + [x for x in leer_recientes() if x != abrir]
    CONFIG.mkdir(parents=True, exist_ok=True)
    RECIENTES.write_text("\n".join(lista[:8]) + "\n", encoding="utf-8")


def categorias():
    propios, steam, heroic = extras(), juegos_steam(), juegos_heroic()
    todos = propios + steam + heroic
    por_abrir = {}
    for j in todos:
        por_abrir.setdefault(j.abrir, j)
    recientes = [por_abrir[a] for a in leer_recientes() if a in por_abrir]
    cats = []
    for nombre, hijos, icono in (("Recientes", recientes, "document-open-recent"),
                                 ("Accesos", [j for j in propios if not j.pasos], None),
                                 ("Combos", [j for j in propios if j.pasos], None),
                                 ("Steam", steam, "steam,com.valvesoftware.Steam"),
                                 ("Epic", heroic, "heroic,com.heroicgameslauncher.hgl")):
        titulo = f"{nombre} ({len(hijos)})" if hijos else nombre
        if nombre in ("Accesos", "Combos"):   # siempre, así quien recién instala sabe dónde cargar lo suyo
            hijos = hijos + [Item("Crear o editar", editar=True, imagen="accessories-text-editor,text-editor")]
        if hijos:
            cats.append(Item(titulo, hijos=hijos, imagen=icono))
    cats.append(Item("Volumen", imagen="audio-volume-high", hijos=[], mezclador=True))
    return cats, todos


PASO_VOLUMEN = re.compile(r"(.+?)\s+(\d{1,3})\s*%$")


def hacer_combo(pasos, todos):
    """Cada paso: el nombre de algo de la ruleta, "App 30%" (volumen de esa app) o algo para abrir tal cual."""
    for paso in pasos:
        try:
            m = PASO_VOLUMEN.match(paso)
            if m:
                quien, nivel = m.group(1).lower(), min(100, int(m.group(2)))
                for f in flujos_de_audio():
                    if quien in (f["clave"].lower(), f["nombre"].lower()):
                        correr(["pactl", "set-sink-input-volume", f["indice"], f"{nivel}%"])
            else:
                item = next((j for j in todos if j.nombre.lower() == paso.lower() and not j.pasos), None)
                abrir(item.abrir if item else paso)
        except (OSError, ValueError):
            pass   # un paso que falla (un programa que no está) no frena los demás


def acciones_volumen(app=None):
    return [Item("Bajar 10 %", volumen="bajar", app=app),
            Item("Silenciar / activar", volumen="silenciar", app=app),
            Item("Subir 10 %", volumen="subir", app=app)]


def hijos_volumen():
    """Lo de adentro de Volumen: "General" y una porción por cada aplicación con el audio abierto ahora."""
    apps = {}
    for s in flujos_de_audio():
        if s["clave"] not in apps:
            apps[s["clave"]] = Item(s["nombre"], imagen=s["icono"], hijos=acciones_volumen(s["clave"]))
    return [Item("General", imagen="audio-volume-high", hijos=acciones_volumen())] + \
        sorted(apps.values(), key=lambda a: a.nombre.lower())


def flujos_de_audio():
    """Cada sonido abierto (una app puede tener varios: Chrome, uno por pestaña). Vacío si no hay pactl."""
    if not shutil.which("pactl"):
        return []
    try:
        datos = json.loads(correr(["pactl", "-f", "json", "list", "sink-inputs"]) or "[]")
    except ValueError:
        return []
    flujos = []
    for d in datos:
        p = d.get("properties", {})
        binario = p.get("application.process.binary") or ""
        nombre = p.get("application.name") or binario or "Sin nombre"
        niveles = [int(c.get("value_percent", "0%").rstrip("%")) for c in d.get("volume", {}).values()]
        flujos.append({"indice": str(d.get("index")), "clave": binario or nombre, "nombre": nombre,
                       "icono": ",".join(x for x in (p.get("application.icon_name"), binario) if x) or None,
                       "nivel": max(niveles) if niveles else 0, "mudo": bool(d.get("mute"))})
    return flujos


def correr(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def volumen_app(app, accion=None):
    """Lo mismo que volumen(), pero solo para los sonidos de una aplicación."""
    flujos = [f for f in flujos_de_audio() if f["clave"] == app]
    if not flujos:
        return "La aplicación ya no tiene audio"
    if accion == "silenciar":
        nuevo = "0" if flujos[0]["mudo"] else "1"   # todos sus sonidos quedan iguales
        for f in flujos:
            correr(["pactl", "set-sink-input-mute", f["indice"], nuevo])
    elif accion:
        for f in flujos:
            nivel = max(0, min(100, f["nivel"] + (10 if accion == "subir" else -10)))
            correr(["pactl", "set-sink-input-volume", f["indice"], f"{nivel}%"])
    f = next((x for x in flujos_de_audio() if x["clave"] == app), None)
    if not f:
        return "La aplicación ya no tiene audio"
    return f"Silenciado ({f['nivel']} %)" if f["mudo"] else f"Volumen: {f['nivel']} %"


def volumen(accion=None, app=None):
    """Cambia el volumen de la salida de audio actual (si se pide) y devuelve cómo quedó, en texto."""
    if app:
        return volumen_app(app, accion)
    if shutil.which("wpctl"):  # PipeWire: lo que usan Bazzite y Pop!_OS
        s = "@DEFAULT_AUDIO_SINK@"
        ordenes = {"bajar": ["wpctl", "set-volume", s, "10%-"],
                   "subir": ["wpctl", "set-volume", "-l", "1.0", s, "10%+"],   # tope 100 %
                   "silenciar": ["wpctl", "set-mute", s, "toggle"]}
        if accion:
            correr(ordenes[accion])
        salida = correr(["wpctl", "get-volume", s])          # "Volume: 0.45 [MUTED]"
        m = re.search(r"([\d.]+)", salida)
        if not m:
            return "Sin control de volumen"
        nivel, mudo = round(float(m.group(1)) * 100), "MUTED" in salida
    elif shutil.which("pactl"):  # PulseAudio
        s = "@DEFAULT_SINK@"
        m = re.search(r"(\d+)%", correr(["pactl", "get-sink-volume", s]))
        nivel = int(m.group(1)) if m else 0
        if accion == "silenciar":
            correr(["pactl", "set-sink-mute", s, "toggle"])
        elif accion:
            nivel = max(0, min(100, nivel + (10 if accion == "subir" else -10)))
            correr(["pactl", "set-sink-volume", s, f"{nivel}%"])
        mudo = "yes" in correr(["pactl", "get-sink-mute", s])
    else:
        return "Sin control de volumen"
    return f"Silenciado ({nivel} %)" if mudo else f"Volumen: {nivel} %"


def abrir(destino):
    if destino.startswith("app:"):   # un programa instalado: el comando de su .desktop, sin los %u, %F, etc.
        app = apps_instaladas().get(destino)
        if not app:
            raise OSError(f"No está instalado: {destino[4:]}")
        cmd = [x.replace("%%", "%") for x in shlex.split(app.comando) if not re.fullmatch(r"%[a-zA-Z]", x)]
        lanzar(cmd)
        return
    destino = os.path.expanduser(destino)
    # Páginas, links y carpetas los abre el programa que el sistema tenga para eso; lo demás es un comando.
    cmd = ["xdg-open", destino] if "://" in destino or os.path.exists(destino) else shlex.split(destino)
    lanzar(cmd)


def lanzar(cmd):
    subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def clase_ruleta():
    """La ventana. Va dentro de una función para importar Qt solo cuando hace falta."""
    global QEvent, QPointF, QRectF, Qt, QColor, QFont, QIcon, QPainter, QPainterPath
    global QPen, QPixmap, QWidget
    from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
    from PySide6.QtWidgets import QWidget

    class Ruleta(QWidget):
        def __init__(self, cats, todos=()):
            super().__init__()
            self.setWindowTitle("Ruleta")
            self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setMouseTracking(True)
            self.categorias = cats
            self.todos = list(todos)   # para encontrar por nombre los pasos de un combo
            self.imagenes = {}
            self.fue_activa = False
            self.editor = None   # la ventana de "Crear o editar", mientras esté abierta
            self.pila = []   # niveles anteriores, para volver con Esc o clic derecho
            self.mostrar(cats, None)
    
        def mostrar(self, items, categoria):
            self.items, self.categoria, self.elegido = items, categoria, -1
            # En la ruleta de bajar/subir, el centro muestra el volumen (general o de esa aplicación).
            self.estado = volumen(None, items[0].app) if items and items[0].volumen else None
            self.update()
    
        def pixmap(self, item):
            if not item.imagen:
                return None
            if item.imagen not in self.imagenes:
                pm = None
                ruta = Path(os.path.expanduser(item.imagen))
                if ruta.is_file():
                    pm = QPixmap(str(ruta))
                else:
                    for nombre in item.imagen.split(","):
                        icono = QIcon.fromTheme(nombre.strip())
                        if not icono.isNull():
                            pm = icono.pixmap(256)
                            break
                self.imagenes[item.imagen] = pm if pm and not pm.isNull() else None
            return self.imagenes[item.imagen]
    
        def centro(self):
            """Siempre en el medio. En Wayland no se sabe dónde está el mouse hasta que se mueve, y seguirlo
            hacía que la ruleta apareciera en el medio y después saltara: mejor que quede siempre en el mismo lugar."""
            return QPointF(self.width() / 2, self.height() / 2)

        def paintEvent(self, _):
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            # Transparente como en Windows. Alfa 1 (no 0) para que el mouse cuente en toda la pantalla y no pase de largo.
            p.fillRect(self.rect(), QColor(0, 0, 0, 1))
            c = self.centro()
            linea = QPen(QColor(255, 255, 255, 112), 1.5)
    
            p.setPen(QPen(QColor(255, 255, 255, 112), 2))
            p.setBrush(QColor(0x12, 0x14, 0x17, 0xDD))
            p.drawEllipse(c, RO, RO)
    
            exterior = QRectF(c.x() - RO, c.y() - RO, 2 * RO, 2 * RO)
            interior = QRectF(c.x() - RI, c.y() - RI, 2 * RI, 2 * RI)
            n = max(1, len(self.items))
            paso = 360 / n
            rm = (RO + RI) / 2 + 10
            for i, item in enumerate(self.items):
                # Ángulos de pantalla: 0 = derecha, -90 = arriba, crecen en sentido horario. Qt los cuenta al revés.
                a0 = -90 - paso / 2 + i * paso
                barrido = min(paso, 359.99)
                camino = QPainterPath()
                camino.arcMoveTo(exterior, -a0)
                camino.arcTo(exterior, -a0, -barrido)
                camino.arcTo(interior, -(a0 + barrido), barrido)
                camino.closeSubpath()
                p.setPen(linea)
                p.setBrush(QColor(255, 255, 255, 0x50) if i == self.elegido else Qt.NoBrush)
                p.drawPath(camino)
    
                a = math.radians(-90 + i * paso)
                ancho = min(150, 0.85 * 2 * math.pi * rm / n)
                p.setPen(QColor(220, 220, 220))
                p.setFont(QFont(p.font().family(), 12 if self.categoria else 15, QFont.DemiBold))
                p.drawText(QRectF(c.x() + rm * math.cos(a) - ancho / 2, c.y() + rm * math.sin(a) - 25, ancho, 50),
                           Qt.AlignCenter | Qt.TextWordWrap, item.nombre.upper())
                if i < 9:
                    p.setPen(QColor(128, 128, 128))
                    p.setFont(QFont(p.font().family(), 9))
                    p.drawText(QRectF(c.x() + (RI + 14) * math.cos(a) - 10, c.y() + (RI + 14) * math.sin(a) - 8, 20, 16),
                               Qt.AlignCenter, str(i + 1))
    
            # Centro: la imagen de lo que estás apuntando, con su nombre abajo.
            r = RI - 8
            item = self.items[self.elegido] if self.elegido >= 0 else None
            pm = self.pixmap(item) if item else None
            circulo = QPainterPath()
            circulo.addEllipse(c, r, r)
            p.save()
            p.setClipPath(circulo)
            if pm:
                esc = pm.scaled(2 * r, 2 * r, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                p.drawPixmap(int(c.x() - esc.width() / 2), int(c.y() - esc.height() / 2), esc)
            else:
                p.fillRect(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), QColor(0x1E, 0x3A, 0x5F) if item else QColor(0x1A, 0x1E, 0x24))
            p.restore()
            p.setPen(QPen(QColor(255, 255, 255, 112), 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, r, r)
    
            if item:
                texto = item.nombre + (f"\n{self.estado}" if self.estado else "")
            else:
                texto = self.estado or (self.categoria.nombre.upper() if self.categoria else "Ctrl+Alt+G")
            caja = QRectF(c.x() - RI + 20, c.y() + RI * 0.3, 2 * RI - 40, 44)
            p.fillRect(caja, QColor(0, 0, 0, 0xAA))
            p.setPen(QColor(255, 255, 255))
            p.setFont(QFont(p.font().family(), 10, QFont.Bold))
            p.drawText(caja, Qt.AlignCenter | Qt.TextWordWrap, texto)
    
        # La porción se elige por la dirección del mouse respecto del centro (como la ruleta del CS).
        def mouseMoveEvent(self, e):
            if not self.items:
                return
            d = e.position() - self.centro()
            if math.hypot(d.x(), d.y()) < 40:
                i = -1
            else:
                paso = 360 / len(self.items)
                angulo = math.degrees(math.atan2(d.y(), d.x()))
                i = int(((angulo + 90 + paso / 2) % 360) // paso) % len(self.items)
            if i != self.elegido:
                self.elegido = i
                self.update()
    
        def mouseReleaseEvent(self, e):
            if e.button() == Qt.LeftButton:
                self.elegir(self.elegido)
            elif e.button() == Qt.RightButton:
                self.atras()
    
        def keyPressEvent(self, e):
            if e.key() == Qt.Key_Escape:
                self.atras()
            elif Qt.Key_1 <= e.key() <= Qt.Key_9:
                self.elegir(e.key() - Qt.Key_1)
    
        def elegir(self, i):
            if not 0 <= i < len(self.items):
                return
            item = self.items[i]
            if item.mezclador:
                item.hijos = hijos_volumen()   # las apps que suenan ahora
            if item.hijos:
                self.pila.append((self.items, self.categoria))
                self.mostrar(item.hijos, item)
            elif item.volumen:
                self.estado = volumen(item.volumen, item.app)   # la ruleta queda abierta
                self.update()
            elif item.editar:
                self.hide()
                self.abrir_editor()
            else:
                self.hide()
                guardar_reciente(item.abrir)
                if item.pasos:
                    hacer_combo(item.pasos, self.todos)
                else:
                    abrir(item.abrir)
    
        def abrir_editor(self):
            from editor import Editor
            if not (self.editor and self.editor.isVisible()):
                self.editor = Editor()
            self.editor.show()
            self.editor.raise_()
            self.editor.activateWindow()

        def atras(self):   # vuelve un nivel (app -> Volumen -> categorías); desde las categorías, cierra
            if self.pila:
                self.mostrar(*self.pila.pop())
            else:
                self.hide()
    
        def abrir_de_nuevo(self):
            """Cada vez que se muestra: datos al día (juegos, accesos, recientes), en las categorías y al medio."""
            cats, self.todos = categorias()
            self.categorias = cats
            self.pila, self.fue_activa = [], False
            self.mostrar(cats, None)
            # Maximizada y no en pantalla completa: COSMIC pone un fondo gris opaco detrás de las ventanas en
            # pantalla completa, y así no se vería lo de atrás. Maximizada ocupa todo menos los paneles.
            self.showMaximized()
            self.raise_()
            self.activateWindow()

        def closeEvent(self, e):   # Alt+F4 o cerrarla desde el sistema: solo se esconde, sigue de fondo
            e.ignore()
            self.hide()

        def changeEvent(self, e):
            # Si pasás a otra ventana, se cierra (solo después de haber tenido el foco alguna vez).
            if e.type() == QEvent.ActivationChange:
                if self.isActiveWindow():
                    self.fue_activa = True
                elif self.fue_activa:
                    self.hide()
            super().changeEvent(e)

    return Ruleta


def tema_de_iconos():
    """En COSMIC, Qt no sabe qué tema de íconos hay y no encuentra los comunes (carpeta, navegador, volumen)."""
    from PySide6.QtGui import QIcon
    if QIcon.themeName() in ("", "hicolor"):
        for tema in ("Cosmic", "Pop", "Adwaita", "breeze"):
            QIcon.setThemeName(tema)
            if QIcon.hasThemeIcon("folder"):
                break


def main():
    args = sys.argv[1:]
    if "--salir" in args:   # termina la que está corriendo de fondo (si hay)
        if avisar(b"salir"):
            import time
            for _ in range(25):   # espera (hasta 5 s) a que termine, así se puede arrancar otra enseguida
                time.sleep(0.2)
                if not avisar(b"nada"):
                    break
        return
    if "--listar" in args:
        for cat in categorias()[0]:
            print(cat.nombre)
            for j in cat.hijos:
                print(f"   {j.nombre:<30} {j.abrir or j.volumen or ''}")
        return
    captura = args[args.index("--captura") + 1] if "--captura" in args else None
    fondo = "--fondo" in args

    # El atajo: si ya hay una ruleta de fondo, que se muestre (o se esconda) y listo. Esto no carga Qt.
    if not captura and avisar(b"nada" if fondo else b"alternar"):
        return

    from PySide6.QtWidgets import QApplication
    from PySide6.QtNetwork import QLocalServer
    Ruleta = clase_ruleta()
    app = QApplication(sys.argv)
    app.setApplicationName("ruleta")
    app.setDesktopFileName("ruleta")
    tema_de_iconos()
    app.setQuitOnLastWindowClosed(False)   # esconderla no la termina: sigue esperando el atajo

    ruleta = Ruleta(*categorias())

    if captura:
        ruleta.resize(2 * (RO + 10), 2 * (RO + 10))
        ruleta.elegido = 1 if len(ruleta.items) > 1 else -1
        ruleta.grab().save(captura)
        if len(ruleta.items) > 1:
            ruleta.elegir(1)
            ruleta.elegido = 1 if len(ruleta.items) > 1 else -1
            ruleta.grab().save(re.sub(r"\.png$", "", captura) + "-adentro.png")
            ruleta.atras()
        ruleta.elegir(len(ruleta.items) - 1)   # Volumen (solo muestra; no cambia nada)
        ruleta.elegido = 1 if len(ruleta.items) > 1 else 0
        ruleta.grab().save(re.sub(r"\.png$", "", captura) + "-volumen.png")
        ruleta.elegir(ruleta.elegido)          # una app (o General): muestra bajar / silenciar / subir
        ruleta.elegido = 0
        ruleta.grab().save(re.sub(r"\.png$", "", captura) + "-app.png")
        return

    SOCKET.parent.mkdir(parents=True, exist_ok=True)
    QLocalServer.removeServer(str(SOCKET))   # uno viejo que quedó de una sesión anterior
    servidor = QLocalServer()
    if not servidor.listen(str(SOCKET)):
        sys.exit(f"No pude escuchar en {SOCKET}: {servidor.errorString()}")

    def mensaje():
        while servidor.hasPendingConnections():
            con = servidor.nextPendingConnection()
            con.waitForReadyRead(200)
            texto = bytes(con.readAll())
            if texto == b"salir":   # el instalador, para cargar la versión nueva o desinstalar
                app.quit()
            elif texto == b"alternar":
                if ruleta.isVisible():
                    ruleta.hide()
                else:
                    ruleta.abrir_de_nuevo()
            con.disconnectFromServer()
    servidor.newConnection.connect(mensaje)

    if not fondo:
        ruleta.abrir_de_nuevo()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
