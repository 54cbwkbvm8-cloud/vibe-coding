$ErrorActionPreference = 'Continue'
$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }

$Work = Join-Path $UserHome 'work\merged'
$Pet = Join-Path $Work 'pet-src'
$Out = Join-Path $Work 'docs\baseline\p1\bridge-self-test'
New-Item -ItemType Directory -Force -Path $Out | Out-Null
Copy-Item (Join-Path $Pet '源码\_build\奶蛙桌宠.exe') (Join-Path $Pet '奶蛙桌宠.exe') -Force

$proc = Start-Process -FilePath (Join-Path $Pet '奶蛙桌宠.exe') `
    -ArgumentList @('--bridge-self-test', (Join-Path $Work 'protocol\samples'), $Out) `
    -WorkingDirectory $Pet -Wait -PassThru
Write-Output "EXIT=$($proc.ExitCode)"
if (Test-Path (Join-Path $Out 'bridge-self-test.txt')) {
    Get-Content (Join-Path $Out 'bridge-self-test.txt') -Tail 30
}