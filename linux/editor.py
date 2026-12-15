# La ventana "Crear o editar" de la ruleta: arma accesos (abren una cosa) y combos (abren varias) sin escribir
# el archivo a mano. Guarda en el mismo ~/.config/ruleta/extras.txt, una línea por vez y sin tocar el resto.

import os
import re
import unicodedata

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout, QWidget)

import ruleta as r   # solo sus funciones: la ruleta que está corriendo es __main__

DATO = Qt.UserRole
PAGINA = re.compile(r"[\w-]+(\.[\w-]+)+(:\d+)?([/?#]\S*)?$")


def simple(texto):
    """Para buscar sin importar mayúsculas ni acentos."""
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))


def icono(imagen):
    if imagen:
        ruta = os.path.expanduser(imagen)
        if os.path.isfile(ruta):
            return QIcon(ruta)
        for nombre in imagen.split(","):
            if QIcon.hasThemeIcon(nombre.strip()):
                return QIcon.fromTheme(nombre.strip())
    return QIcon.fromTheme("application-x-executable")


def sin_simbolos(destino):
    """En el archivo, | y + separan cosas: en una página se pueden escribir de otra forma."""
    if re.match(r"https?://", destino):
        camino, pregunta, resto = destino.replace("|", "%7C").partition("?")
        destino = camino.replace("+", "%2B") + pregunta + resto.replace("+", "%20")   # después del ?, + es un espacio
    return destino


class Editor(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Ruleta: accesos y combos")
        self.resize(980, 620)
        self.apps = r.apps_instaladas()
        self.actual = None      # el Item que se está editando; None si es uno nuevo
        self.original = None    # cómo estaba al abrirlo, para saber si hay cambios sin guardar

        self.lista = QListWidget()
        self.lista.setIconSize(QSize(24, 24))
        self.lista.itemClicked.connect(self.elegir_de_lista)
        nuevo = QPushButton("+ Nuevo")
        nuevo.clicked.connect(lambda: self.seguro_de_salir() and self.cargar(None))
        texto = QPushButton("Abrir como texto")
        texto.setFlat(True)
        texto.clicked.connect(lambda: r.abrir(str(r.CONFIG / "extras.txt")))
        izquierda = QVBoxLayout()
        for w in (QLabel("<b>En tu ruleta</b>"), nuevo, self.lista, texto):
            izquierda.addWidget(w)

        self.nombre = QLineEdit()
        self.nombre.setMaxLength(40)
        self.nombre.textChanged.connect(self.actualizar)
        self.pasos = QListWidget()
        self.pasos.setIconSize(QSize(28, 28))
        self.pasos.setDragDropMode(QAbstractItemView.InternalMove)
        self.pasos.model().rowsMoved.connect(self.actualizar)
        self.ayuda = QLabel()
        self.ayuda.setWordWrap(True)
        self.ayuda.setMinimumHeight(3 * self.ayuda.fontMetrics().height())
        quitar = QPushButton("Quitar de la lista")
        quitar.clicked.connect(self.quitar)
        QShortcut(QKeySequence.Delete, self.pasos, self.quitar, context=Qt.WidgetShortcut)
        self.borrar_boton = QPushButton("Borrar")
        self.borrar_boton.clicked.connect(self.borrar)
        self.probar_boton = QPushButton("Probar")
        self.probar_boton.clicked.connect(lambda: r.hacer_combo(self.lista_de_pasos(), self.todos))
        self.guardar_boton = QPushButton("Guardar")
        self.guardar_boton.setDefault(True)
        self.guardar_boton.clicked.connect(self.guardar)
        botones = QHBoxLayout()
        botones.addWidget(self.borrar_boton)
        botones.addStretch()
        botones.addWidget(self.probar_boton)
        botones.addWidget(self.guardar_boton)
        medio = QVBoxLayout()
        for w in (QLabel("<b>Nombre</b>"), self.nombre, QLabel("<b>Qué abre</b>"), self.pasos, quitar, self.ayuda):
            medio.addWidget(w)
        medio.addLayout(botones)

        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Buscá un programa o juego, o pegá un link")
        self.buscar.setClearButtonEnabled(True)
        self.buscar.textChanged.connect(self.mostrar_opciones)
        self.buscar.returnPressed.connect(lambda: self.opciones.count() and self.agregar_opcion(self.opciones.item(0)))
        self.opciones = QListWidget()
        self.opciones.setIconSize(QSize(28, 28))
        self.opciones.itemClicked.connect(self.agregar_opcion)
        carpeta = QPushButton("Agregar una carpeta...")
        carpeta.clicked.connect(self.agregar_carpeta)
        derecha = QVBoxLayout()
        for w in (QLabel("<b>Agregar</b> (un clic lo suma)"), self.buscar, self.opciones, carpeta):
            derecha.addWidget(w)

        todo = QHBoxLayout(self)
        todo.setSpacing(18)
        todo.addLayout(izquierda, 2)
        todo.addLayout(medio, 3)
        todo.addLayout(derecha, 3)
        self.cargar(None)

    # --- Los datos ---

    def releer(self):
        self.propios = r.extras()
        self.juegos = r.juegos_steam() + r.juegos_heroic()
        self.todos = self.propios + self.juegos
        self.lista.clear()
        for titulo, items in (("Combos", [j for j in self.propios if j.pasos]),
                              ("Accesos", [j for j in self.propios if not j.pasos])):
            if items:
                cabecera = QListWidgetItem(titulo.upper())
                cabecera.setFlags(Qt.NoItemFlags)
                self.lista.addItem(cabecera)
            for j in items:
                fila = QListWidgetItem(icono(j.imagen), j.nombre)
                fila.setData(DATO, j)
                self.lista.addItem(fila)
                if self.actual and j.linea == self.actual.linea:
                    self.lista.setCurrentItem(fila)

    def buscar_paso(self, paso):
        """El acceso, juego o programa al que se refiere un paso, o None si es una página, carpeta o comando."""
        for j in self.todos:
            if j.nombre.lower() == paso.lower() and not j.pasos:
                return j
        for j in self.juegos:
            if j.abrir == paso:
                return j
        if paso in self.apps:
            return self.apps[paso]
        return next((a for a in self.apps.values() if a.comando.split()[0].split("/")[-1] == paso), None)

    def describir(self, paso):
        volumen = r.PASO_VOLUMEN.match(paso)
        if volumen:
            return f"{volumen.group(1)} al {volumen.group(2)} % de volumen", "audio-volume-high"
        item = self.buscar_paso(paso)
        if item:
            return item.nombre, item.imagen
        if os.path.isdir(os.path.expanduser(paso)):
            return os.path.basename(paso.rstrip("/")) or paso, "folder"
        if "://" in paso:
            return re.sub(r"^https?://(www\.)?", "", paso).rstrip("/"), "web-browser"
        return paso.removeprefix("app:"), None

    @staticmethod
    def como_paso(item):
        """El nombre, que se lee mejor en el archivo, salvo que tenga algo que ahí significa otra cosa."""
        raro = "+" in item.nombre or "|" in item.nombre or r.PASO_VOLUMEN.match(item.nombre)
        return sin_simbolos(item.abrir) if raro else item.nombre

    # --- Lo que se está editando ---

    def cargar(self, item):
        self.actual = item
        self.releer()
        self.pasos.clear()
        for paso in (item.pasos or [item.abrir]) if item else []:
            self.agregar(paso)
        self.nombre.setText(item.nombre if item else "")
        self.original = self.estado()
        self.buscar.clear()
        self.mostrar_opciones()
        self.actualizar()
        self.buscar.setFocus()

    def lista_de_pasos(self):
        return [self.pasos.item(i).data(DATO) for i in range(self.pasos.count())]

    def estado(self):
        return self.nombre.text().strip(), self.lista_de_pasos()

    def sugerido(self):
        return " y ".join(self.describir(p)[0] for p in self.lista_de_pasos())[:40]

    def actualizar(self, *_):
        n = self.pasos.count()
        self.nombre.setPlaceholderText(self.sugerido() or "Por ejemplo: Trabajar")
        self.ayuda.setText(
            "Elegí a la derecha lo que querés que abra." if n == 0 else
            "Abre una sola cosa: va a <b>Accesos</b>. Sumale otra y se vuelve un combo." if n == 1 else
            f"Abre {n} cosas juntas: va a <b>Combos</b>. Arrastralas para cambiar el orden.")
        self.guardar_boton.setEnabled(n > 0)
        self.probar_boton.setEnabled(n > 0)
        self.borrar_boton.setVisible(self.actual is not None)

    def agregar(self, paso):
        nombre, imagen = self.describir(paso)
        fila = QListWidgetItem(icono(imagen), nombre)
        fila.setData(DATO, paso)
        fila.setToolTip(paso)
        self.pasos.addItem(fila)
        self.actualizar()

    def quitar(self):
        if self.pasos.currentRow() >= 0:
            self.pasos.takeItem(self.pasos.currentRow())
            self.actualizar()

    # --- Lo que se puede agregar ---

    def mostrar_opciones(self, *_):
        texto = self.buscar.text().strip()
        palabras = simple(texto).split()
        self.opciones.clear()

        def opcion(nombre, imagen, paso):
            fila = QListWidgetItem(icono(imagen), nombre)
            fila.setData(DATO, paso)
            self.opciones.addItem(fila)

        if "://" in texto or PAGINA.match(texto):
            opcion(f"Página: {texto}", "web-browser", sin_simbolos(texto if "://" in texto else "https://" + texto))
        accesos = [j for j in self.propios if not j.pasos and not (self.actual and j.linea == self.actual.linea)]
        encontrados = []
        for j, paso in ([(j, self.como_paso(j)) for j in accesos + self.juegos] +
                        [(a, a.abrir) for a in self.apps.values()]):
            donde = simple(getattr(j, "busqueda", "") + " " + j.nombre)
            if all(p in donde for p in palabras):
                en_nombre = all(p in simple(j.nombre) for p in palabras)   # primero los que coinciden en el nombre
                encontrados.append((not en_nombre, simple(j.nombre), len(encontrados), j, paso))
        for *_, j, paso in sorted(encontrados, key=lambda e: e[:3]):
            opcion(j.nombre, j.imagen, paso)
        if texto and not self.opciones.count():
            opcion(f"Comando: {texto}", None, texto)

    def agregar_opcion(self, fila):
        self.agregar(fila.data(DATO))
        if self.buscar.text():
            self.buscar.clear()
        self.buscar.setFocus()

    def agregar_carpeta(self):
        ruta = QFileDialog.getExistingDirectory(self, "Elegí una carpeta", str(r.HOME))
        if ruta:
            self.agregar(ruta)

    # --- Guardar, borrar, salir ---

    def avisar(self, texto):
        QMessageBox.warning(self, "Ruleta", texto)
        return False

    def icono_de(self, pasos):
        return next((i for i in (self.describir(p)[1] for p in pasos) if i), None)

    def guardar(self):
        pasos = self.lista_de_pasos()
        nombre = self.nombre.text().strip() or self.sugerido().replace("|", "-").lstrip("# ")
        if not pasos:
            return self.avisar("Agregá al menos una cosa para abrir.")
        if not nombre or "|" in nombre or nombre.startswith("#"):
            return self.avisar("El nombre no puede tener | ni empezar con #.")
        if any(j.nombre.lower() == nombre.lower() and not (self.actual and j.linea == self.actual.linea)
               for j in self.propios):
            return self.avisar(f"Ya hay algo que se llama «{nombre}». Ponele otro nombre.")

        es_combo = len(pasos) > 1 or bool(r.PASO_VOLUMEN.match(pasos[0]))
        if es_combo:
            pasos = [sin_simbolos(p) for p in pasos]
            destino = "combo: " + " + ".join(pasos)
        else:   # un acceso guarda lo que abre, no el nombre de otro acceso
            item = next((j for j in self.todos if j.nombre.lower() == pasos[0].lower() and not j.pasos), None)
            es_el_mismo = item and self.actual and item.linea == self.actual.linea
            destino = item.abrir if item and not es_el_mismo else pasos[0]
        malo = next((p for p in (pasos if es_combo else [destino]) if "|" in p or (es_combo and "+" in p)), None)
        if malo:
            return self.avisar(f"No se puede guardar «{malo}» porque tiene un | o un +.")

        imagen = self.actual.imagen if self.actual else None
        viejos = (self.actual.pasos or [self.actual.abrir]) if self.actual else []
        if not imagen or imagen == self.icono_de(viejos):   # el que puso el usuario a mano no se toca
            imagen = self.icono_de(pasos)
        linea = f"{nombre} | {destino}" + (f" | {imagen}" if imagen and "|" not in imagen else "")

        viejo = nuevo = None
        if self.actual and not self.actual.pasos:   # puede que otros combos lo usen por su nombre
            viejo = self.actual.nombre
            nuevo = sin_simbolos(self.actual.abrir) if es_combo else self.como_paso(r.Item(nombre, abrir=destino))
        try:
            r.guardar_extra(self.actual.linea if self.actual else None, linea, viejo, nuevo)
        except OSError as e:
            return self.avisar(f"No pude guardar: {e}")
        self.cargar(next((j for j in r.extras() if j.linea == linea), None))
        self.ayuda.setText(f"✓ Guardado. Está en la ruleta, en <b>{'Combos' if es_combo else 'Accesos'}</b>.")
        return True

    def borrar(self):
        if QMessageBox.question(self, "Ruleta", f"¿Borrar «{self.actual.nombre}» de la ruleta?") != QMessageBox.Yes:
            return
        es_acceso = not self.actual.pasos
        try:   # los combos que lo usaban siguen abriendo lo mismo
            r.guardar_extra(self.actual.linea, None, self.actual.nombre if es_acceso else None,
                            sin_simbolos(self.actual.abrir) if es_acceso else None)
        except OSError as e:
            self.avisar(f"No pude borrar: {e}")
            return
        self.cargar(None)

    def seguro_de_salir(self):
        """False si hay cambios sin guardar y prefiere quedarse."""
        if self.estado() == self.original:
            return True
        b = QMessageBox.question(self, "Ruleta", "Hay cambios sin guardar. ¿Los guardo?",
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        return self.guardar() if b == QMessageBox.Save else b == QMessageBox.Discard

    def elegir_de_lista(self, fila):
        item = fila.data(DATO)
        if item and self.seguro_de_salir():   # guardar rehace la lista: se busca de nuevo por su línea
            self.cargar(next((j for j in r.extras() if j.linea == item.linea), None))
        else:
            self.releer()

    def closeEvent(self, e):
        if self.seguro_de_salir():
            e.accept()
        else:
            e.ignore()
