#requires -Version 5.1
param(
    [string]$OutDir = 'C:\Users\LOCAL_USER\work\merged\docs\baseline\p4\p2-leftovers'
)
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }
$Work = Join-Path $UserHome 'work\merged'
$Pet = Join-Path $Work 'pet-src'
$Exe = Join-Path $Pet '奶蛙桌宠.exe'
$Settings = Join-Path $env:LOCALAPPDATA 'NaiwaDesktopPet\settings.ini'
$DropResult = Join-Path $env:LOCALAPPDATA 'NaiwaDesktopPet\drop-test.txt'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$fail = 0

# --- menu enabled/disabled probe (no popup needed) ---
foreach ($connected in @('0', '1')) {
    $name = if ($connected -eq '1') { 'menu-connected.txt' } else { 'menu-disconnected.txt' }
    $path = Join-Path $OutDir $name
    $proc = Start-Process -FilePath $Exe -ArgumentList @('--menu-probe', $path, $connected) -WorkingDirectory $Pet -Wait -PassThru
    $lines = if (Test-Path $path) { Get-Content $path -Encoding UTF8 } else { @() }
    $expected = $connected
    $bad = @($lines | Where-Object { $_ -notmatch ('=' + $expected + '$') })
    if ($proc.ExitCode -ne 0 -or $lines.Count -lt 7 -or $bad.Count -gt 0) {
        Write-Output ("MENU_{0}=FAIL exit={1} lines={2} bad={3}" -f $connected, $proc.ExitCode, $lines.Count, $bad.Count)
        $fail++
    } else {
        Write-Output ("MENU_{0}=PASS items={1}" -f $connected, $lines.Count)
    }
}

# --- one-time drop: recycle + hunger ---
$backup = Join-Path $OutDir 'settings-before.ini'
if (Test-Path $Settings) { Copy-Item $Settings $backup -Force }
$file = Join-Path $OutDir ("one-time-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + ".txt")
Set-Content -Path $file -Value 'one-time drop test' -Encoding UTF8
try {
    $proc = Start-Process -FilePath $Exe -ArgumentList @('--drop-test', $file) -WorkingDirectory $Pet -Wait -PassThru
    $text = if (Test-Path $DropResult) { Get-Content $DropResult -Encoding UTF8 } else { @() }
    if (Test-Path $DropResult) { Copy-Item $DropResult (Join-Path $OutDir 'drop-test.txt') -Force }
    $joined = $text -join "`n"
    $ok = ($proc.ExitCode -eq 0) -and ($joined -match 'RESULT=PASS') -and
          ($joined -match 'Recycled=True') -and ($joined -match 'HungerChanged=True') -and
          (-not (Test-Path $file))
    if ($ok) { Write-Output 'DROP_FEED=PASS' } else { Write-Output ("DROP_FEED=FAIL exit={0}" -f $proc.ExitCode); $fail++ }
} finally {
    if (Test-Path $backup) { Copy-Item $backup $Settings -Force }
}

Copy-Item (Join-Path $OutDir '*') '\\Mac\Home\Documents\naiwarongheban\merged\docs\baseline\p4\p2-leftovers\' -Force
if ($fail -eq 0) { Write-Output 'P2_LEFTOVERS=PASS'; exit 0 } else { Write-Output 'P2_LEFTOVERS=FAIL'; exit 1 }
