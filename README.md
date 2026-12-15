# Ruleta (Ctrl+Alt+G)

Ruleta estilo menú de compra del CS para abrir juegos de Steam y Epic, accesos propios, combos y controlar el
volumen (general y por aplicación). Windows 10/11 y Linux (Bazzite, Pop!_OS).

- En Windows aparece donde está el mouse; en Linux, en el medio de la pantalla. Mové el mouse hacia una porción y hacé clic, o apretá su número (1-9).
- Esc o clic derecho: vuelve un nivel o la cierra.
- Categorías: Recientes, Accesos, Combos, Steam, Epic (Heroic en Linux) y Volumen.

## Instalar (o actualizar)

**Windows** — en PowerShell:

```powershell
irm https://raw.githubusercontent.com/Kameth11/ruleta/main/instalar-web.ps1 | iex
```

Sin internet / desde un pendrive: copiá la carpeta y hacé doble clic en `windows\instalar.cmd`
(si aparece "Windows protegió su PC": Más información → Ejecutar de todas formas).
Se instala en `%LOCALAPPDATA%\Ruleta` y arranca sola con Windows. No hace falta nada más que el PowerShell de Windows.

**Linux** — en una terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/Kameth11/ruleta/main/instalar-web.sh | bash
```

O desde la carpeta: `bash linux/instalar.sh`. La primera vez baja unos 200 MB (Qt) y no pide contraseña.
En GNOME y COSMIC el atajo Ctrl+Alt+G queda solo; en KDE (Bazzite) el instalador te dice cómo asignarlo.
Desinstalar: `bash linux/instalar.sh --desinstalar`.

## Tus accesos y combos

**Linux:** Ctrl+Alt+G → Combos (o Accesos) → **Crear o editar**. Se abre una ventana donde buscás programas, juegos
o páginas y los sumás con un clic. Con una sola cosa queda en Accesos; con dos o más, es un combo que abre todo junto.

**Windows:** Ctrl+Alt+G → Accesos → **Editar accesos** abre el archivo de texto.

Los dos guardan en un archivo que también se puede editar a mano (actualizar no lo pisa):

- Windows: `%LOCALAPPDATA%\Ruleta\extras.txt`
- Linux: `~/.config/ruleta/extras.txt`

El formato está explicado adentro:

```
Nombre | qué abrir | ícono (opcional)
YouTube | https://www.youtube.com
Jugar CS2 | combo: Discord + Counter-Strike 2 + Chrome 30%
```

## Licencia

MIT: podés usarlo, cambiarlo y compartirlo libremente. Ver [LICENSE](LICENSE).
