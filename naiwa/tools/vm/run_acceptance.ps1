#requires -Version 5.1
param(
    [string]$OutDir = 'C:\Users\LOCAL_USER\work\merged\docs\baseline\p2b\acceptance'
)
$ErrorActionPreference='Continue'
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
& 'C:\Users\LOCAL_USER\work\merged\app\.venv\Scripts\python.exe' 'C:\Users\LOCAL_USER\work\merged\tools\vm\acceptance\acceptance.py' $OutDir 2>&1
$code = $LASTEXITCODE
Write-Output ("ACCEPTANCE_EXIT=" + $code)
