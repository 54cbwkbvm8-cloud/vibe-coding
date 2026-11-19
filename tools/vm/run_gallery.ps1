#requires -Version 5.1
param([string]$OutDir='C:\Users\LOCAL_USER\work\merged\docs\baseline\p3\previews')
$ErrorActionPreference='Continue'
$env:QT_QPA_PLATFORM='offscreen'
$python='C:\Users\LOCAL_USER\work\merged\app\.venv\Scripts\python.exe'
$gallery='C:\Users\LOCAL_USER\work\merged\app\src\ai_quiz_overlay\ui\design\gallery.py'
foreach ($theme in @('light','dark')) {
    & $python $gallery --theme $theme --out (Join-Path $OutDir ("gallery-" + $theme + ".png")) 2>&1 | Select-Object -Last 1
    Write-Output ("GALLERY " + $theme + " EXIT=" + $LASTEXITCODE)
}
