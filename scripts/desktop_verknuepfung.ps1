# Legt die Verknuepfung "Jarvis" auf dem Desktop an (erlaubt von Oliver am 2026-11-30, nur diese Datei).
# Klick: Laeuft Jarvis nicht, startet er (ohne Konsolenfenster). Laeuft er schon, geht nur das Fenster auf.
# Die Verknuepfung laesst sich per Rechtsklick an die Taskleiste anheften.
# Entfernen: die Datei "Jarvis.lnk" auf dem Desktop loeschen.
# Seit 2026-12-06: Oliver hat sie absichtlich geloescht. Claude ruft dieses Skript nicht mehr auf,
# nur Oliver selbst, wenn er sie wieder will.

$projekt = Split-Path $PSScriptRoot -Parent
$ziel = Join-Path ([Environment]::GetFolderPath("Desktop")) "Jarvis.lnk"

$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut($ziel)
$lnk.TargetPath = Join-Path $projekt ".venv\Scripts\pythonw.exe"
$lnk.Arguments = "-m backend.main"
$lnk.WorkingDirectory = $projekt
$lnk.IconLocation = (Join-Path $projekt "data\jarvis.ico") + ",0"
$lnk.Description = "Jarvis Sprachassistent"
$lnk.Save()

Write-Output "Verknuepfung angelegt: $ziel"
