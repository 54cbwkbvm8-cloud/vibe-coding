$ErrorActionPreference = 'Continue'

$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }

$WorkOut = Join-Path $UserHome 'work\merged\docs\baseline'

# The pet is a WinExe, so console redirection produces an empty file.
# The authoritative result is pet-self-test\self-test.txt.
$Empty = Join-Path $WorkOut 'pet-self-test.log'
if ((Test-Path $Empty) -and ((Get-Item $Empty).Length -eq 0)) {
    Remove-Item $Empty -Force
}

& (Join-Path $PSScriptRoot 'report-versions.ps1')
& (Join-Path $PSScriptRoot 'copy-baseline.ps1')