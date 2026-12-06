# Sicherung von Jarvis mit robocopy nach D:\Jarvis-Sicherung\<Name>
# Aufruf im Projektordner:  powershell -File scripts\sicherung.ps1 6h
#
# Mit dabei ist alles ausser der Python Umgebung, den Modellen (lassen sich neu laden) und dem
# Test Gedaechtnis. Ausdruecklich dabei: privat\gedaechtnis und privat\notizen (Olivers Gedaechtnis).

param([Parameter(Mandatory = $true)][string]$Name)

$quelle = Split-Path -Parent $PSScriptRoot
$ziel = "D:\Jarvis-Sicherung\$Name"
robocopy $quelle $ziel /E /XD "$quelle\.venv" "$quelle\data\models" "$quelle\data\test_gedaechtnis" __pycache__ /NFL /NDL /NJH /NP
if ($LASTEXITCODE -ge 8) { Write-Host "Sicherung FEHLGESCHLAGEN (robocopy Code $LASTEXITCODE)"; exit 1 }
foreach ($teil in "privat\gedaechtnis", "privat\notizen") {
    if ((Test-Path "$quelle\$teil") -and -not (Test-Path "$ziel\$teil")) {
        Write-Host "FEHLT in der Sicherung: $teil"; exit 1
    }
}
Write-Host "Sicherung fertig: $ziel (mit privat\gedaechtnis und privat\notizen)"
exit 0
