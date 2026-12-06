# Einmalig: bei GitHub anmelden, damit Claude das Repository "jarvis" anlegen und hochladen kann.
# Oliver muss das selbst machen (Anmeldung im Browser). Aufruf im Projektordner:
#     powershell -File scripts\github_anmelden.ps1
# Es oeffnet sich der Browser mit einem Code. Die Anmeldung wird nur in D:\Jarvis\werkzeuge_extern\gh-config
# gespeichert (nicht im Repository, nicht in %APPDATA%).

$wurzel = Split-Path -Parent $PSScriptRoot
$env:GH_CONFIG_DIR = Join-Path $wurzel "werkzeuge_extern\gh-config"
$gh = Join-Path $wurzel "werkzeuge_extern\gh\bin\gh.exe"
& $gh auth login --hostname github.com --git-protocol https --web --scopes repo
& $gh auth status
