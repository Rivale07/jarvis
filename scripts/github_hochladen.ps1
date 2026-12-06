# Legt (falls noetig) das private GitHub Repository "jarvis" an und laedt den Stand hoch.
# Claude ruft das auf, Oliver nie. Braucht einmal scripts\github_anmelden.ps1.
# Nur Einstellungen im Projekt (git --local), nichts global.

$ErrorActionPreference = "Stop"
$wurzel = Split-Path -Parent $PSScriptRoot
$env:GH_CONFIG_DIR = Join-Path $wurzel "werkzeuge_extern\gh-config"
$gh = Join-Path $wurzel "werkzeuge_extern\gh\bin\gh.exe"
$git = Join-Path $wurzel "werkzeuge_extern\git\cmd\git.exe"

& $gh auth status *> $null
if ($LASTEXITCODE -ne 0) { Write-Host "Nicht bei GitHub angemeldet: zuerst scripts\github_anmelden.ps1"; exit 1 }

$besitzer = & $gh api user --jq .login
& $gh repo view "$besitzer/jarvis" *> $null
if ($LASTEXITCODE -ne 0) {
    & $gh repo create "$besitzer/jarvis" --private --description "Jarvis, persoenlicher Sprachassistent" | Out-Null
    Write-Host "Privates Repository $besitzer/jarvis angelegt"
}
$sichtbar = & $gh repo view "$besitzer/jarvis" --json visibility --jq .visibility
if ($sichtbar -ne "PRIVATE") { Write-Host "ABBRUCH: $besitzer/jarvis ist nicht privat ($sichtbar)"; exit 1 }

& $git -C $wurzel remote remove origin 2>$null
& $git -C $wurzel remote add origin "https://github.com/$besitzer/jarvis.git"
# Anmeldung fuer git ueber gh, nur fuer dieses Repository
& $git -C $wurzel config --local credential.helper ""
& $git -C $wurzel config --local --add credential.helper "!'$($gh.Replace('\','/'))' auth git-credential"
& $git -C $wurzel push -u origin main
Write-Host "Hochgeladen: https://github.com/$besitzer/jarvis (privat)"
