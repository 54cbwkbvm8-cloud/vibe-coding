#requires -Version 5.1
param(
    [string]$OutDir = 'C:\Users\LOCAL_USER\work\merged\docs\baseline\p3\radius-v2'
)
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$python = 'C:\Users\LOCAL_USER\work\merged\app\.venv\Scripts\python.exe'
$test = 'C:\Users\LOCAL_USER\work\merged\app\tests\test_corner_radius.py'
$env:QT_QPA_PLATFORM = 'offscreen'
foreach ($scale in @('1', '2')) {
    $env:QT_SCALE_FACTOR = $scale
    $lines = & $python $test --emit
    $code = $LASTEXITCODE
    $path = Join-Path $OutDir ("measure-{0}x.json" -f $scale)
    [System.IO.File]::WriteAllText($path, (($lines -join "`n") + "`n"),
        (New-Object System.Text.UTF8Encoding($false)))
    Write-Output ("MEASURE {0}x EXIT={1}" -f $scale, $code)
}
Remove-Item Env:QT_SCALE_FACTOR -ErrorAction SilentlyContinue
Write-Output 'DONE'