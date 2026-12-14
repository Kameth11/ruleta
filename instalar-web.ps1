# Instalación de una línea en Windows (pegar en PowerShell):
#   irm https://raw.githubusercontent.com/Kameth11/ruleta/main/instalar-web.ps1 | iex
# Baja la última versión de GitHub y corre windows\instalar.ps1. Sirve también para actualizar.
$ErrorActionPreference = 'Stop'
$tmp = Join-Path $env:TEMP "ruleta-$(Get-Random)"
New-Item -ItemType Directory $tmp | Out-Null
try {
    Invoke-WebRequest 'https://codeload.github.com/Kameth11/ruleta/zip/refs/heads/main' -OutFile "$tmp\ruleta.zip" -UseBasicParsing
    Expand-Archive "$tmp\ruleta.zip" $tmp
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$tmp\ruleta-main\windows\instalar.ps1"
} finally {
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
