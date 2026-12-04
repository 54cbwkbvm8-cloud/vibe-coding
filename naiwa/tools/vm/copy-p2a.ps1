$ErrorActionPreference = 'Stop'
$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }
$Src = Join-Path $UserHome 'work\merged\docs\baseline\p2a'
$Dst = '\\Mac\Home\Documents\naiwarongheban\merged\docs\baseline\p2a'
New-Item -ItemType Directory -Force -Path $Dst | Out-Null
Copy-Item -Path (Join-Path $Src '*') -Destination $Dst -Recurse -Force
Write-Output 'COPIED'
Get-ChildItem $Dst -Recurse -File | Select-Object FullName, Length | Format-Table -AutoSize | Out-String | Write-Output