$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'

$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }

$Work = Join-Path $UserHome 'work\merged'
$App = Join-Path $Work 'app'
$Out = Join-Path $Work 'docs\baseline\p1'
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$VenvPy = Join-Path $App '.venv\Scripts\python.exe'
$Log = Join-Path $Out 'python-tests.log'

Push-Location $App
& $VenvPy -m unittest discover -s tests -v 2>&1 | Out-File $Log -Encoding utf8
$code = $LASTEXITCODE
Pop-Location
Write-Output "EXIT=$code"
Get-Content $Log -Tail 30