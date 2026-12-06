# Jarvis beim Anmelden an Windows automatisch starten.
# Legt eine Verknuepfung im Autostart Ordner an. Ohne Konsolenfenster (pythonw),
# ohne Browser Tab (--autostart). Das Fenster oeffnet man ueber das Tray Symbol.
# Entfernen: scripts\autostart_aus.ps1

$projekt = Split-Path $PSScriptRoot -Parent
$ziel = Join-Path ([Environment]::GetFolderPath("Startup")) "Jarvis.lnk"

$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut($ziel)
$lnk.TargetPath = Join-Path $projekt ".venv\Scripts\pythonw.exe"
$lnk.Arguments = "-m backend.main --autostart"
$lnk.WorkingDirectory = $projekt
$lnk.Description = "Jarvis Sprachassistent"
$lnk.Save()

Write-Output "Autostart eingerichtet: $ziel"
