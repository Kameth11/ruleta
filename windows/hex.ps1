# Ruleta estilo menú de compra del CS para abrir juegos de Steam y Epic, y los accesos y combos de extras.txt.
# Primero las categorías (Recientes, Accesos, Combos, Steam, Epic, Volumen) y, al elegir una, la ruleta con lo de adentro.
# Aparece centrada donde está el mouse.
# Volumen muestra "General" y cada aplicación que tiene el audio abierto; adentro: bajar, silenciar, subir.
# En Volumen, elegir no cierra la ruleta: podés bajar o subir varias veces seguidas.
# Queda cargada en segundo plano (arranca con Windows) y aparece al instante con Ctrl+Alt+G.
# Uso: mové el mouse hacia una porción y hacé clic (cuenta la dirección, no hace falta estar justo encima).
# Teclas: 1-9 elige la porción con ese número. Esc o clic derecho: vuelve un nivel o, en las categorías, la esconde.
# Para cerrarla del todo: Administrador de tareas, el proceso "Windows PowerShell".
# -Listar: muestra lo que encontró. -Captura <png>: guarda imágenes de la ruleta y sale.
param([switch]$Listar, [string]$Captura)

Add-Type -AssemblyName PresentationFramework

function Get-Juegos {
    # Primero los accesos de extras.txt, en el orden del archivo; después los juegos, por nombre.
    $extras = @(Get-Content "$PSScriptRoot\extras.txt" -Encoding UTF8 -ErrorAction SilentlyContinue |
        Where-Object { $_.Trim() -and -not $_.TrimStart().StartsWith('#') } |
        ForEach-Object {
            $c = $_ -split '\|' | ForEach-Object { [Environment]::ExpandEnvironmentVariables($_.Trim()) }
            if ($c.Count -ge 2 -and $c[0] -and $c[1]) {
                $pasos = if ($c[1] -match '^combo:\s*(.+)$') { @($Matches[1] -split '\+' | ForEach-Object Trim | Where-Object { $_ }) }
                [pscustomobject]@{
                    Categoria = $(if ($pasos) { 'Combos' } else { 'Accesos' }); Nombre = $c[0]; Abrir = $c[1]; Imagenes = $null
                    Icono = $(if ($c.Count -ge 3) { $c[2] } elseif (-not $pasos) { $c[1] })
                    Pasos = $pasos
                }
            }
        })

    $lista = @()

    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    if ($steam) {
        $steam = $steam -replace '/', '\'
        $bibliotecas = @($steam) + (Select-String -Path "$steam\steamapps\libraryfolders.vdf" -Pattern '"path"\s+"(.+)"' -ErrorAction SilentlyContinue |
            ForEach-Object { $_.Matches[0].Groups[1].Value -replace '\\\\', '\' })
        $lista += $bibliotecas | Where-Object { $_ } | ForEach-Object { $_.TrimEnd('\').ToLower() } | Select-Object -Unique |
            ForEach-Object { Get-ChildItem "$_\steamapps\appmanifest_*.acf" -ErrorAction SilentlyContinue } |
            ForEach-Object {
                $t = Get-Content $_.FullName -Raw
                $id = [regex]::Match($t, '"appid"\s+"(\d+)"').Groups[1].Value
                if ($id -and $id -ne '228980') {  # 228980 = Steamworks Common Redistributables, no es un juego
                    [pscustomobject]@{
                        Categoria = 'Steam'
                        Nombre    = [regex]::Match($t, '"name"\s+"([^"]+)"').Groups[1].Value
                        Abrir     = "steam://rungameid/$id"
                        Imagenes  = "$steam\appcache\librarycache\$id"
                    }
                }
            }
    }

    Get-ChildItem "$env:ProgramData\Epic\EpicGamesLauncher\Data\Manifests\*.item" -ErrorAction SilentlyContinue | ForEach-Object {
        $m = Get-Content $_.FullName -Raw | ConvertFrom-Json
        # Se saltean los DLC (tienen un juego principal distinto de sí mismos).
        if ($m.bIsApplication -and (-not $m.MainGameAppName -or $m.MainGameAppName -eq $m.AppName)) {
            $lista += [pscustomobject]@{
                Categoria = 'Epic'
                Nombre    = $m.DisplayName -replace '®|™', ''
                Abrir     = "com.epicgames.launcher://apps/$($m.CatalogNamespace)%3A$($m.CatalogItemId)%3A$($m.AppName)?action=launch&silent=true"
                Imagenes  = $null   # Epic no guarda portadas en la PC
            }
        }
    }

    $extras + @($lista | Sort-Object Abrir -Unique | Sort-Object Nombre)
}

Add-Type -AssemblyName System.Drawing, System.Windows.Forms

# Ícono: de un .exe saca su ícono; una imagen la carga tal cual. Si no hay, null.
function Get-Icono($ruta) {
    if (-not $ruta -or -not (Test-Path -LiteralPath $ruta -PathType Leaf)) { return $null }
    try {
        if ($ruta -match '\.exe$') {
            $ico = [Drawing.Icon]::ExtractAssociatedIcon($ruta)
            return [Windows.Interop.Imaging]::CreateBitmapSourceFromHIcon($ico.Handle, [Windows.Int32Rect]::Empty,
                [Windows.Media.Imaging.BitmapSizeOptions]::FromEmptyOptions())
        }
        $img = New-Object Windows.Media.Imaging.BitmapImage
        $img.BeginInit(); $img.UriSource = [uri]$ruta; $img.CacheOption = 'OnLoad'; $img.EndInit()
        return $img
    } catch { return $null }   # un ícono que no se puede leer no rompe el menú
}

function Get-Portada($carpeta) {
    if (-not $carpeta) { return $null }
    # Steam no guarda siempre la misma imagen: se usa la primera que haya, en este orden.
    $archivos = Get-ChildItem $carpeta -Recurse -File -ErrorAction SilentlyContinue
    foreach ($n in 'library_600x900.jpg', 'library_capsule.jpg', 'library_header.jpg', 'library_hero.jpg') {
        $a = $archivos | Where-Object Name -eq $n | Select-Object -First 1
        if ($a) { return Get-Icono $a.FullName }
    }
    $null
}

$archivoRecientes = "$PSScriptRoot\recientes.txt"

# Recientes: lo último que abriste primero, sin repetir, hasta 8.
function Save-Reciente($abrir) {
    $lista = @($abrir) + @(Get-Content $archivoRecientes -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -ne $abrir })
    Set-Content $archivoRecientes ($lista | Select-Object -First 8) -Encoding UTF8
}

# Combo: cada paso es el nombre de algo de la ruleta, "App 30%" (volumen de esa app) o algo para abrir tal cual.
function Invoke-Combo($pasos) {
    foreach ($paso in $pasos) {
        try {
            if ($paso -match '^(.+?)\s+(\d{1,3})\s*%$') {
                $n = $Matches[1]; $pct = [int]$Matches[2]
                $app = [Ruleta.Mezclador]::Listar() | Where-Object { $_.Clave -eq $n -or $_.Nombre -eq $n } | Select-Object -First 1
                if ($app -and $pct -ne $app.Volumen) { [void][Ruleta.Mezclador]::Cambiar($app.Clave, $pct - $app.Volumen) }
            } else {
                $destino = ($script:todos | Where-Object { $_.Nombre -eq $paso -and -not $_.Pasos } | Select-Object -First 1).Abrir
                Start-Process $(if ($destino) { $destino } else { $paso })
            }
        } catch { }   # un paso que falla (un programa que no está) no frena los demás
    }
}

if ($Listar) { Get-Juegos | Format-Table Categoria, Nombre, Abrir -AutoSize; return }

$RO = 300                 # radio de afuera de la ruleta
$RI = 105                 # radio del círculo del centro
$C = $RO + 10             # centro del dibujo
$color = { param($a, $r, $g, $b) New-Object Windows.Media.SolidColorBrush ([Windows.Media.Color]::FromArgb($a, $r, $g, $b)) }
$rellenoNormal = & $color 0x00 0 0 0
$rellenoElegido = & $color 0x50 0xFF 0xFF 0xFF
$linea = & $color 0x70 0xFF 0xFF 0xFF
$inv = [Globalization.CultureInfo]::InvariantCulture

$canvas = New-Object Windows.Controls.Canvas -Property @{ Width = 2 * $C; Height = 2 * $C }
$win = New-Object Windows.Window
$win.WindowStyle = 'None'; $win.AllowsTransparency = $true; $win.Topmost = $true
$win.ShowInTaskbar = $false; $win.SizeToContent = 'WidthAndHeight'
$win.Background = [Windows.Media.Brushes]::Transparent
$win.Content = $canvas

$script:categorias = @()  # nivel de arriba: cada categoría tiene sus Hijos
$script:actual = @()      # lo que muestra la ruleta ahora (categorías o lo de una categoría)
$script:enCategoria = $null
$script:sectores = @()
$script:elegido = -1
$script:firma = $null

# Punto de la circunferencia de radio $r en el ángulo $grados (0 = derecha, -90 = arriba), en texto para la geometría.
function Get-Punto($r, $grados) {
    $a = [math]::PI / 180 * $grados
    ($C + $r * [math]::Cos($a)).ToString('0.##', $inv) + ',' + ($C + $r * [math]::Sin($a)).ToString('0.##', $inv)
}

function Select-Porcion($i) {
    if ($script:elegido -ge 0) { $script:sectores[$script:elegido].Fill = $rellenoNormal }
    $script:elegido = $i
    if ($i -lt 0) {
        $centro.Fill = & $color 0xFF 0x1A 0x1E 0x24
        $centroTexto.Text = if ($script:estado) { $script:estado } elseif ($script:enCategoria) { $script:enCategoria.Nombre.ToUpper() } else { 'Ctrl+Alt+G' }
        return
    }
    $script:sectores[$i].Fill = $rellenoElegido
    $item = $script:actual[$i]
    $centro.Fill = if ($item.Img) { New-Object Windows.Media.ImageBrush $item.Img -Property @{ Stretch = 'UniformToFill' } } else { & $color 0xFF 0x1E 0x3A 0x5F }
    $centroTexto.Text = if ($script:estado) { "$($item.Nombre)`n$($script:estado)" } else { $item.Nombre }
}

# Carga categorías e imágenes; solo si cambió algo desde la última vez (así abre al instante).
function Update-Datos {
    $nuevos = Get-Juegos
    $firma = ($nuevos | ForEach-Object { "$($_.Categoria)>$($_.Nombre)>$($_.Abrir)>$($_.Icono)" }) -join '|'
    if ($firma -eq $script:firma) { return }
    $script:firma = $firma

    foreach ($j in $nuevos) {
        $img = if ($j.PSObject.Properties['Icono']) { Get-Icono $j.Icono } else { Get-Portada $j.Imagenes }
        $j | Add-Member -NotePropertyName Img -NotePropertyValue $img -Force
    }
    $script:todos = $nuevos
    $script:editar = [pscustomobject]@{ Nombre = 'Editar accesos'; Abrir = "$PSScriptRoot\extras.txt"; Img = (Get-Icono "$env:WINDIR\System32\notepad.exe") }
    $script:imgSteam = Get-Icono ((Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamExe -replace '/', '\')
}

# Las categorías se arman en cada apertura (Recientes cambia cada vez que abrís algo).
function Update-Categorias {
    $recientes = @(Get-Content $archivoRecientes -Encoding UTF8 -ErrorAction SilentlyContinue |
        ForEach-Object { $a = $_; $script:todos | Where-Object Abrir -eq $a | Select-Object -First 1 })
    $script:categorias = @(foreach ($nombre in 'Recientes', 'Accesos', 'Combos', 'Steam', 'Epic') {
        # @(...) afuera: con un solo elemento, PowerShell 5.1 lo desarma y .Count da vacío.
        $hijos = @(if ($nombre -eq 'Recientes') { $recientes } else { $script:todos | Where-Object Categoria -eq $nombre })
        if ($nombre -eq 'Accesos') { $hijos += $script:editar }   # siempre, así quien recién instala sabe dónde cargar lo suyo
        if ($hijos.Count) {
            [pscustomobject]@{
                Nombre = "$nombre ($($hijos.Count))"; Hijos = $hijos
                Img = $(if ($nombre -eq 'Steam') { $script:imgSteam } else { $null })
            }
        }
    }) + [pscustomobject]@{ Nombre = 'Volumen'; Img = $null; Mezclador = $true; Hijos = @() }   # los Hijos se arman al abrirla
}

# Lo de adentro de Volumen: "General" y una porción por cada aplicación que tiene el audio abierto en este momento.
function Get-HijosVolumen {
    $general = [pscustomobject]@{
        Nombre = 'General'; Img = $null
        # Tecla = la tecla de volumen de Windows que se aprieta; Veces = cuántas (cada una mueve 2 %).
        Hijos = @(
            [pscustomobject]@{ Nombre = 'Bajar 10 %'; Tecla = 0xAE; Veces = 5; Img = $null }
            [pscustomobject]@{ Nombre = 'Silenciar / activar'; Tecla = 0xAD; Veces = 1; Img = $null }
            [pscustomobject]@{ Nombre = 'Subir 10 %'; Tecla = 0xAF; Veces = 5; Img = $null }
        )
    }
    $apps = foreach ($a in ([Ruleta.Mezclador]::Listar() | Sort-Object Nombre)) {
        [pscustomobject]@{
            Nombre = $a.Nombre; Img = (Get-Icono $a.Ruta)
            # App = proceso al que se le cambia el volumen; Delta = cuánto (0 = silenciar / activar).
            Hijos = @(
                [pscustomobject]@{ Nombre = 'Bajar 10 %'; App = $a.Clave; Delta = -10; Img = $null }
                [pscustomobject]@{ Nombre = 'Silenciar / activar'; App = $a.Clave; Delta = 0; Img = $null }
                [pscustomobject]@{ Nombre = 'Subir 10 %'; App = $a.Clave; Delta = 10; Img = $null }
            )
        }
    }
    @($general) + @($apps)
}

function Format-Volumen($app) {
    if (-not $app) { 'La aplicación ya no tiene audio' }
    elseif ($app.Mudo) { "Silenciado ($($app.Volumen) %)" }
    else { "Volumen: $($app.Volumen) %" }
}

# Volumen por aplicación: lo mismo que usa el mezclador de volumen de Windows (Core Audio, por COM).
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;

namespace Ruleta {
    [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumeratorCom { }

    // Las interfaces COM se declaran en el orden exacto de sus métodos; los que no se usan quedan como relleno.
    [ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDeviceEnumerator {
        int EnumAudioEndpoints();
        [PreserveSig] int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice device);
    }
    [ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDevice {
        [PreserveSig] int Activate(ref Guid iid, int clsCtx, IntPtr activationParams, [MarshalAs(UnmanagedType.IUnknown)] out object iface);
    }
    [ComImport, Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAudioSessionManager2 {
        int GetAudioSessionControl(); int GetSimpleAudioVolume();
        [PreserveSig] int GetSessionEnumerator(out IAudioSessionEnumerator sessions);
    }
    [ComImport, Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAudioSessionEnumerator {
        [PreserveSig] int GetCount(out int count);
        [PreserveSig] int GetSession(int index, out IAudioSessionControl2 session);
    }
    [ComImport, Guid("bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAudioSessionControl2 {
        [PreserveSig] int GetState(out int state);
        int GetDisplayName(); int SetDisplayName(); int GetIconPath(); int SetIconPath();
        int GetGroupingParam(); int SetGroupingParam();
        int RegisterAudioSessionNotification(); int UnregisterAudioSessionNotification();
        int GetSessionIdentifier(); int GetSessionInstanceIdentifier();
        [PreserveSig] int GetProcessId(out uint pid);
        [PreserveSig] int IsSystemSoundsSession();
    }
    [ComImport, Guid("87CE5498-68D6-44E5-9215-6DA47EF883D8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ISimpleAudioVolume {
        [PreserveSig] int SetMasterVolume(float level, ref Guid context);
        [PreserveSig] int GetMasterVolume(out float level);
        [PreserveSig] int SetMute(bool mute, ref Guid context);
        [PreserveSig] int GetMute(out bool mute);
    }

    public class AppAudio { public string Clave; public string Nombre; public string Ruta; public int Volumen; public bool Mudo; }

    public static class Mezclador {
        // Sesiones de audio de la salida predeterminada (parlantes / auriculares), con su proceso.
        static List<KeyValuePair<Process, ISimpleAudioVolume>> Sesiones() {
            var lista = new List<KeyValuePair<Process, ISimpleAudioVolume>>();
            var enumerador = (IMMDeviceEnumerator)(new MMDeviceEnumeratorCom());
            IMMDevice disp;
            if (enumerador.GetDefaultAudioEndpoint(0, 1, out disp) != 0) return lista;   // 0 = salida, 1 = multimedia
            Guid iid = typeof(IAudioSessionManager2).GUID;
            object o;
            if (disp.Activate(ref iid, 23, IntPtr.Zero, out o) != 0) return lista;
            IAudioSessionEnumerator sesiones;
            if (((IAudioSessionManager2)o).GetSessionEnumerator(out sesiones) != 0) return lista;
            int n;
            sesiones.GetCount(out n);
            for (int i = 0; i < n; i++) {
                IAudioSessionControl2 s;
                if (sesiones.GetSession(i, out s) != 0) continue;
                int estado;
                s.GetState(out estado);
                if (estado == 2 || s.IsSystemSoundsSession() == 0) continue;   // 2 = ya terminó; 0 = sonidos de Windows
                uint pid;
                s.GetProcessId(out pid);
                Process p;
                try { p = Process.GetProcessById((int)pid); } catch { continue; }   // el programa ya se cerró
                lista.Add(new KeyValuePair<Process, ISimpleAudioVolume>(p, (ISimpleAudioVolume)s));
            }
            return lista;
        }

        // Una entrada por programa (Chrome con varias pestañas sonando aparece una sola vez).
        public static List<AppAudio> Listar() {
            var porClave = new Dictionary<string, AppAudio>(StringComparer.OrdinalIgnoreCase);
            foreach (var kv in Sesiones()) {
                string clave = kv.Key.ProcessName;
                if (porClave.ContainsKey(clave)) continue;
                var app = new AppAudio { Clave = clave, Nombre = clave };
                try {   // nombre lindo ("Google Chrome") y ruta para el ícono; falla con programas de administrador
                    var m = kv.Key.MainModule;
                    app.Ruta = m.FileName;
                    if (!string.IsNullOrEmpty(m.FileVersionInfo.FileDescription)) app.Nombre = m.FileVersionInfo.FileDescription;
                } catch { }
                float v; bool mudo;
                kv.Value.GetMasterVolume(out v);
                kv.Value.GetMute(out mudo);
                app.Volumen = (int)Math.Round(v * 100);
                app.Mudo = mudo;
                porClave[clave] = app;
            }
            return new List<AppAudio>(porClave.Values);
        }

        // delta en puntos (-10 / +10); delta 0 = alterna el silencio. Devuelve cómo quedó (null si ya no suena).
        public static AppAudio Cambiar(string clave, int delta) {
            Guid ctx = Guid.Empty;
            bool? mudoNuevo = null;
            foreach (var kv in Sesiones()) {
                if (!string.Equals(kv.Key.ProcessName, clave, StringComparison.OrdinalIgnoreCase)) continue;
                if (delta != 0) {
                    float v;
                    kv.Value.GetMasterVolume(out v);
                    kv.Value.SetMasterVolume(Math.Max(0f, Math.Min(1f, v + delta / 100f)), ref ctx);
                } else {
                    if (mudoNuevo == null) { bool m; kv.Value.GetMute(out m); mudoNuevo = !m; }   // todas quedan iguales
                    kv.Value.SetMute(mudoNuevo.Value, ref ctx);
                }
            }
            foreach (var a in Listar())
                if (string.Equals(a.Clave, clave, StringComparison.OrdinalIgnoreCase)) return a;
            return null;
        }
    }
}
'@

# Simula las teclas multimedia de volumen: Windows cambia el volumen y muestra su propio indicador.
Add-Type -Namespace Ruleta -Name Teclado -MemberDefinition '[DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);'
function Send-TeclaVolumen($vk, $veces) {
    for ($k = 0; $k -lt $veces; $k++) {
        [Ruleta.Teclado]::keybd_event($vk, 0, 0, [UIntPtr]::Zero)   # apretar
        [Ruleta.Teclado]::keybd_event($vk, 0, 2, [UIntPtr]::Zero)   # soltar
    }
}

function Show-Ruleta($items, $categoria) {
    $script:actual = @($items)
    $script:enCategoria = $categoria
    $script:elegido = -1
    # En la ruleta de una aplicación, el centro muestra su volumen.
    $primero = $script:actual | Select-Object -First 1
    $script:estado = if ($primero -and $primero.PSObject.Properties['App']) {
        Format-Volumen ([Ruleta.Mezclador]::Listar() | Where-Object Clave -eq $primero.App | Select-Object -First 1)
    } else { $null }

    $canvas.Children.Clear()
    $fondo = New-Object Windows.Shapes.Ellipse -Property @{
        Width = 2 * $RO; Height = 2 * $RO; Fill = (& $color 0xDD 0x12 0x14 0x17); Stroke = $linea; StrokeThickness = 2
    }
    [Windows.Controls.Canvas]::SetLeft($fondo, $C - $RO); [Windows.Controls.Canvas]::SetTop($fondo, $C - $RO)
    [void]$canvas.Children.Add($fondo)

    $n = [math]::Max(1, $script:actual.Count)
    $paso = 360 / $n
    $grande = if ($paso -gt 180) { 1 } else { 0 }
    $script:sectores = @()

    for ($i = 0; $i -lt $script:actual.Count; $i++) {
        $j = $script:actual[$i]
        $a0 = -90 - $paso / 2 + $i * $paso          # la porción 0 queda centrada arriba
        $a1 = $a0 + [math]::Min($paso, 359.99)
        $sector = New-Object Windows.Shapes.Path -Property @{ Fill = $rellenoNormal; Stroke = $linea; StrokeThickness = 1.5 }
        $sector.Data = [Windows.Media.Geometry]::Parse(
            "M $(Get-Punto $RO $a0) A $RO,$RO 0 $grande 1 $(Get-Punto $RO $a1) L $(Get-Punto $RI $a1) A $RI,$RI 0 $grande 0 $(Get-Punto $RI $a0) Z")
        [void]$canvas.Children.Add($sector)
        $script:sectores += $sector

        # Nombre en el medio de la porción; los textos no reciben el mouse.
        $a = [math]::PI / 180 * (-90 + $i * $paso)
        $rm = ($RO + $RI) / 2 + 10
        $anchoTexto = [math]::Min(150, 0.85 * 2 * [math]::PI * $rm / $n)
        $nombre = New-Object Windows.Controls.TextBlock -Property @{
            Text = $j.Nombre.ToUpper(); Width = $anchoTexto; TextAlignment = 'Center'; TextWrapping = 'Wrap'
            FontSize = $(if ($categoria) { 12 } else { 16 }); FontWeight = 'SemiBold'
            Foreground = [Windows.Media.Brushes]::Gainsboro; IsHitTestVisible = $false
        }
        [Windows.Controls.Canvas]::SetLeft($nombre, $C + $rm * [math]::Cos($a) - $anchoTexto / 2)
        [Windows.Controls.Canvas]::SetTop($nombre, $C + $rm * [math]::Sin($a) - 16)
        [void]$canvas.Children.Add($nombre)

        if ($i -lt 9) {
            $numero = New-Object Windows.Controls.TextBlock -Property @{
                Text = "$($i + 1)"; Width = 20; TextAlignment = 'Center'; FontSize = 11
                Foreground = [Windows.Media.Brushes]::Gray; IsHitTestVisible = $false
            }
            [Windows.Controls.Canvas]::SetLeft($numero, $C + ($RI + 14) * [math]::Cos($a) - 10)
            [Windows.Controls.Canvas]::SetTop($numero, $C + ($RI + 14) * [math]::Sin($a) - 8)
            [void]$canvas.Children.Add($numero)
        }
    }

    # Centro: muestra la portada (o el ícono) de lo que estás apuntando, con su nombre abajo.
    $script:centro = New-Object Windows.Shapes.Ellipse -Property @{
        Width = 2 * ($RI - 8); Height = 2 * ($RI - 8); Stroke = $linea; StrokeThickness = 2; IsHitTestVisible = $false
    }
    [Windows.Controls.Canvas]::SetLeft($centro, $C - $RI + 8); [Windows.Controls.Canvas]::SetTop($centro, $C - $RI + 8)
    [void]$canvas.Children.Add($centro)
    $script:centroTexto = New-Object Windows.Controls.TextBlock -Property @{
        Width = 2 * $RI - 40; TextAlignment = 'Center'; TextWrapping = 'Wrap'; FontSize = 13; FontWeight = 'Bold'
        Foreground = [Windows.Media.Brushes]::White; IsHitTestVisible = $false
        Background = (& $color 0xAA 0 0 0)
    }
    [Windows.Controls.Canvas]::SetLeft($centroTexto, $C - $RI + 20); [Windows.Controls.Canvas]::SetTop($centroTexto, $C + $RI * 0.35)
    [void]$canvas.Children.Add($centroTexto)
    Select-Porcion -1
}

# Elegir: una categoría abre su ruleta; un acceso o juego se abre y la ruleta se esconde.
function Invoke-Porcion($i) {
    if ($i -lt 0 -or $i -ge $script:actual.Count) { return }
    $item = $script:actual[$i]
    if ($item.PSObject.Properties['Mezclador']) { $item.Hijos = Get-HijosVolumen }   # las apps que suenan ahora
    if ($item.PSObject.Properties['Hijos']) {
        $script:pila.Push([pscustomobject]@{ Items = $script:actual; Categoria = $script:enCategoria })
        Show-Ruleta $item.Hijos $item
        return
    }
    # Volumen: la ruleta queda abierta para poder repetir.
    if ($item.PSObject.Properties['Tecla']) { Send-TeclaVolumen $item.Tecla $item.Veces; return }
    if ($item.PSObject.Properties['App']) {
        $script:estado = Format-Volumen ([Ruleta.Mezclador]::Cambiar($item.App, $item.Delta))
        Select-Porcion $i
        return
    }
    $win.Hide()
    Save-Reciente $item.Abrir
    if ($item.Pasos) { Invoke-Combo $item.Pasos } else { Start-Process $item.Abrir }
}

# Atrás: vuelve un nivel (app -> Volumen -> categorías); desde las categorías, esconde la ruleta.
$script:pila = New-Object System.Collections.Stack
function Undo-Nivel {
    if ($script:pila.Count) { $antes = $script:pila.Pop(); Show-Ruleta $antes.Items $antes.Categoria } else { $win.Hide() }
}

# La porción se elige por la dirección del mouse respecto del centro (como la ruleta del CS).
$canvas.add_MouseMove({
    param($s, $e)
    if (-not $script:actual.Count) { return }
    $p = $e.GetPosition($canvas)
    $dx = $p.X - $C; $dy = $p.Y - $C
    if ([math]::Sqrt($dx * $dx + $dy * $dy) -lt 40) { if ($script:elegido -ge 0) { Select-Porcion -1 }; return }
    $paso = 360 / $script:actual.Count
    $angulo = [math]::Atan2($dy, $dx) * 180 / [math]::PI
    $i = [int][math]::Floor(((($angulo + 90 + $paso / 2) % 360) + 360) % 360 / $paso) % $script:actual.Count
    if ($i -ne $script:elegido) { Select-Porcion $i }
})
$canvas.add_MouseLeftButtonUp({ Invoke-Porcion $script:elegido })
$canvas.add_MouseRightButtonUp({ Undo-Nivel })

$win.add_KeyDown({
    param($s, $e)
    if ($e.Key -eq 'Escape') { Undo-Nivel; return }
    if ("$($e.Key)" -match '^(D|NumPad)([1-9])$') { Invoke-Porcion ([int]$Matches[2] - 1) }
})
$win.add_Deactivated({ $win.Hide() })                       # clic afuera: se esconde
$win.add_Closing({ param($s, $e) $e.Cancel = $true; $win.Hide() })   # Alt+F4 también solo la esconde

Update-Datos
Update-Categorias
Show-Ruleta $script:categorias $null

if ($Captura) {
    # Dos imágenes de prueba: las categorías con una apuntada, y adentro de la segunda categoría.
    function Save-Png($ruta) {
        $canvas.Measure([Windows.Size]::new($canvas.Width, $canvas.Height))
        $canvas.Arrange([Windows.Rect]::new(0, 0, $canvas.Width, $canvas.Height))
        $bmp = New-Object Windows.Media.Imaging.RenderTargetBitmap ([int]$canvas.Width), ([int]$canvas.Height), 96, 96, 'Pbgra32'
        $bmp.Render($canvas)
        $png = New-Object Windows.Media.Imaging.PngBitmapEncoder
        $png.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bmp))
        $f = [IO.File]::Create($ruta); $png.Save($f); $f.Close()
    }
    if ($script:actual.Count -gt 1) { Select-Porcion 1 }
    Save-Png $Captura
    if ($script:actual.Count -gt 1) {
        Invoke-Porcion 1
        if ($script:actual.Count -gt 1) { Select-Porcion 1 }
        Save-Png ($Captura -replace '\.png$', '-adentro.png')
        Undo-Nivel
    }
    Invoke-Porcion ($script:actual.Count - 1)   # Volumen (solo muestra; no cambia nada)
    if ($script:actual.Count -gt 1) { Select-Porcion 1 }
    Save-Png ($Captura -replace '\.png$', '-volumen.png')
    if ($script:actual.Count -gt 1) {
        Invoke-Porcion 1
        Select-Porcion 0
        Save-Png ($Captura -replace '\.png$', '-app.png')
    }
    return
}

# Tecla global Ctrl+Alt+G: la registra este proceso, que queda escuchando sin ventana visible.
Add-Type -ReferencedAssemblies PresentationCore, WindowsBase -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Windows.Interop;
public static class TeclaGlobal {
    [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr hWnd, int id, uint mod, uint vk);
    public static event Action Apretada;
    public static bool Registrar(IntPtr hwnd, uint mod, uint vk) {
        if (!RegisterHotKey(hwnd, 1, mod, vk)) return false;
        HwndSource.FromHwnd(hwnd).AddHook((IntPtr h, int msg, IntPtr w, IntPtr l, ref bool handled) => {
            if (msg == 0x0312 && Apretada != null) { Apretada(); handled = true; }   // 0x0312 = WM_HOTKEY
            return IntPtr.Zero;
        });
        return true;
    }
}
'@

$hwnd = (New-Object Windows.Interop.WindowInteropHelper $win).EnsureHandle()
# 0x2 Ctrl + 0x1 Alt + 0x4000 sin repetir al mantener apretado; 0x47 = G
if (-not [TeclaGlobal]::Registrar($hwnd, 0x4003, 0x47)) {
    return   # Ctrl+Alt+G ya está tomada: casi siempre porque el menú ya está corriendo.
}

[TeclaGlobal]::add_Apretada({
    if ($win.IsVisible) { $win.Hide(); return }   # la misma tecla la esconde
    Update-Datos
    Update-Categorias
    $script:pila.Clear()
    Show-Ruleta $script:categorias $null          # siempre arranca en las categorías
    $win.Show()
    $win.UpdateLayout()
    # Centrada en el mouse, sin salirse de la pantalla donde está. Windows da píxeles; WPF usa otra unidad (escala).
    $aWpf = [Windows.PresentationSource]::FromVisual($win).CompositionTarget.TransformFromDevice
    $mouse = [Windows.Forms.Cursor]::Position
    $zona = [Windows.Forms.Screen]::FromPoint($mouse).WorkingArea
    $m = $aWpf.Transform([Windows.Point]::new($mouse.X, $mouse.Y))
    $z1 = $aWpf.Transform([Windows.Point]::new($zona.Left, $zona.Top))
    $z2 = $aWpf.Transform([Windows.Point]::new($zona.Right, $zona.Bottom))
    $win.Left = [math]::Max($z1.X, [math]::Min($m.X - $win.ActualWidth / 2, $z2.X - $win.ActualWidth))
    $win.Top = [math]::Max($z1.Y, [math]::Min($m.Y - $win.ActualHeight / 2, $z2.Y - $win.ActualHeight))
    [void]$win.Activate()
})

[Windows.Threading.Dispatcher]::Run()
