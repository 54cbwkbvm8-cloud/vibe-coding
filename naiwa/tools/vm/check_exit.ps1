param([string]$Module)
$ErrorActionPreference = 'Continue'
Set-Location 'C:\Users\LOCAL_USER\work\merged\app'
& '.venv\Scripts\python.exe' -m unittest $Module *> 'C:\Users\LOCAL_USER\work\merged\exit3.log'
Write-Output ("EXIT=" + $LASTEXITCODE)
Get-Content 'C:\Users\LOCAL_USER\work\merged\exit3.log' -Tail 4
