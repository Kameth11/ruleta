@echo off
rem Doble clic para instalar o actualizar la ruleta en esta PC.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalar.ps1"
pause
