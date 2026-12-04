#requires -Version 5.1
param(
    [string]$OutDir = 'C:\Users\LOCAL_USER\work\merged\docs\baseline\p3\previews'
)
$ErrorActionPreference='Continue'
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$python = 'C:\Users\LOCAL_USER\work\merged\app\.venv\Scripts\python.exe'
$script = 'C:\Users\LOCAL_USER\work\merged\app\src\ai_quiz_overlay\ui\design\previews.py'
$env:QT_QPA_PLATFORM = 'offscreen'
foreach ($theme in @('light','dark')) {
    foreach ($scale in @('1','2')) {
        $env:QT_SCALE_FACTOR = $scale
        $dir = Join-Path $OutDir ("{0}x" -f $scale)
        & $python $script --theme $theme --out $dir 2>&1 | Select-Object -Last 2
        Write-Output ("PREVIEW " + $theme + " " + $scale + "x EXIT=" + $LASTEXITCODE)
    }
}
Remove-Item Env:QT_SCALE_FACTOR -ErrorAction SilentlyContinue
$trans = 'C:\Users\LOCAL_USER\work\merged\app\src\ai_quiz_overlay\ui\design\transparency.py'
& $python $trans --out (Join-Path $OutDir 'transparency') 2>&1 | Select-Object -Last 2
Write-Output ("TRANSPARENCY_EXIT=" + $LASTEXITCODE)
Write-Output 'DONE'
