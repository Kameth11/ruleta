# Instala la ruleta en esta PC: la copia a %LOCALAPPDATA%\Ruleta, la deja arrancando con Windows y la inicia.
# Se puede correr desde un pendrive o una carpeta descargada. Volver a correrlo actualiza sin perder tus accesos.
$origen = $PSScriptRoot
$destino = Join-Path $env:LOCALAPPDATA 'Ruleta'
$script = Join-Path $destino 'hex.ps1'
$ps = "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe"
$argumentos = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -STA -File `"$script`""

# Cierra la que esté corriendo (de esta carpeta o de una instalación vieja).
Get-CimInstance Win32_Process -Filter "Name = 'powershell.exe'" |
    Where-Object { $_.CommandLine -like '*hex.ps1*' -and $_.CommandLine -notlike '*-Captura*' -and $_.CommandLine -notlike '*-Listar*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force; "Cerré la versión anterior (proceso $($_.ProcessId))" }

New-Item -ItemType Directory -Force $destino | Out-Null
Copy-Item "$origen\hex.ps1" $destino -Force
if (-not (Test-Path "$destino\extras.txt")) { Copy-Item "$origen\extras.txt" $destino }   # tus accesos no se pisan
Get-ChildItem $destino -File | Unblock-File   # quita la marca de "bajado de internet"
"Instalada en: $destino"
"Tus accesos y combos: $destino\extras.txt"

$sh = New-Object -ComObject WScript.Shell
$lnk = $sh.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Startup')) 'Juegos (hex).lnk'))
$lnk.TargetPath = $ps; $lnk.Arguments = $argumentos; $lnk.WindowStyle = 7
$steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamExe
$lnk.IconLocation = if ($steam) { ($steam -replace '/', '\') + ',0' } else { "$ps,0" }
$lnk.Save()
"Arranca con Windows: $($lnk.FullName)"

$p = Start-Process $ps -ArgumentList $argumentos -WindowStyle Hidden -PassThru
Start-Sleep -Seconds 4
if ($p.HasExited) { "ERROR: la ruleta se cerró sola. Probablemente Ctrl+Alt+G ya la usa otro programa." }
else { "Listo: la ruleta está corriendo (proceso $($p.Id)). Apretá Ctrl+Alt+G." }
