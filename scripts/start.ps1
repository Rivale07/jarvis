# Startet Jarvis aus dem Projektordner.
Set-Location (Split-Path $PSScriptRoot -Parent)
& .\.venv\Scripts\python.exe -m backend.main
