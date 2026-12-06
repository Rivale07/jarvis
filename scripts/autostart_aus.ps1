# Autostart von Jarvis wieder entfernen. Loescht nur die Verknuepfung aus scripts\autostart_an.ps1.

$ziel = Join-Path ([Environment]::GetFolderPath("Startup")) "Jarvis.lnk"
if (Test-Path $ziel) {
    Remove-Item $ziel
    Write-Output "Autostart entfernt: $ziel"
} else {
    Write-Output "Kein Autostart eingerichtet."
}
