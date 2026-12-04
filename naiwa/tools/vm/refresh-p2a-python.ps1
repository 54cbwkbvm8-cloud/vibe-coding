$ErrorActionPreference = 'Continue'
$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }
$Work = Join-Path $UserHome 'work\merged'
& (Join-Path $PSScriptRoot 'run-python-tests.ps1')
Copy-Item (Join-Path $Work 'docs\baseline\p1\python-tests.log') `
    (Join-Path $Work 'docs\baseline\p2a\python-tests.log') -Force
& (Join-Path $PSScriptRoot 'copy-p2a.ps1') | Out-Null
Write-Output 'REFRESHED'