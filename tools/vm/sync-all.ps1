#requires -Version 5.1
$ErrorActionPreference = 'Stop'
$Src = '\\Mac\Home\Documents\naiwarongheban\merged'
$Work = 'C:\Users\LOCAL_USER\work\merged'
New-Item -ItemType Directory -Force -Path $Work | Out-Null

function Sync-Dir([string]$Name, [switch]$Mirror) {
    $s = Join-Path $Src $Name
    $d = Join-Path $Work $Name
    New-Item -ItemType Directory -Force -Path $d | Out-Null
    $mode = if ($Mirror) { '/MIR' } else { '/E' }
    & robocopy $s $d $mode /XD .venv __pycache__ .git _build bin obj /NFL /NDL /NJH /NJS /NP /R:2 /W:2 | Out-Null
    $code = $LASTEXITCODE
    if ($code -ge 8) { throw "robocopy $Name failed with $code" }
    Write-Output ("SYNC $Name=" + $code)
}

Sync-Dir 'app' -Mirror
Sync-Dir 'pet-src'
Sync-Dir 'protocol' -Mirror
Sync-Dir 'tools' -Mirror
Sync-Dir 'docs'
Copy-Item (Join-Path $Src 'requirements-hashes.txt') $Work -Force
Write-Output 'SYNCED'
