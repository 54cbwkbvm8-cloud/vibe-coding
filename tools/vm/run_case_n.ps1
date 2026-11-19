#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$TestName,
    [int]$Count = 10,
    [Parameter(Mandatory=$true)][string]$LogDir,
    [string]$AppRoot = 'C:\Users\LOCAL_USER\work\merged\app',
    [string]$Python = ''
)
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
if (-not $Python) { $Python = Join-Path $AppRoot '.venv\Scripts\python.exe' }
$fail = 0
Push-Location $AppRoot
for ($i = 1; $i -le $Count; $i++) {
    $out = Join-Path $LogDir ("out-{0:D2}.txt" -f $i)
    & $Python -m unittest -v $TestName 2>&1 | Out-File $out -Encoding utf8
    $code = $LASTEXITCODE
    if ($code -ne 0) { $fail++; Write-Output ("RUN {0} FAIL exit={1}" -f $i, $code) }
    else { Write-Output ("RUN {0} PASS" -f $i) }
}
Pop-Location
Write-Output ("TOTAL {0} FAIL {1}" -f $Count, $fail)
if ($fail -eq 0) { exit 0 } else { exit 1 }
