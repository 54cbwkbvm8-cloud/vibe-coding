$ErrorActionPreference = 'Stop'

$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }

$WorkOut = Join-Path $UserHome 'work\merged\docs\baseline'
$HostOut = '\\Mac\Home\Documents\naiwarongheban\merged\docs\baseline'
New-Item -ItemType Directory -Force -Path $HostOut | Out-Null

Copy-Item -Path (Join-Path $WorkOut '*') -Destination $HostOut -Recurse -Force
Write-Output 'COPIED'
Get-ChildItem -Path $HostOut -Recurse -File | Select-Object FullName, Length | Format-Table -AutoSize | Out-String | Write-Output