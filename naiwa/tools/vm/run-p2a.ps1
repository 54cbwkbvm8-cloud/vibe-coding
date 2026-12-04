#requires -Version 5.1
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'
$env:DOTNET_CLI_UI_LANGUAGE = 'en'
$env:DOTNET_NOLOGO = '1'

$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }

$Work = Join-Path $UserHome 'work\merged'
$App  = Join-Path $Work 'app'
$Pet  = Join-Path $Work 'pet-src'
$Out  = Join-Path $Work 'docs\baseline\p2a'
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$Dotnet = Join-Path $UserHome '.dotnet\dotnet.exe'
$VenvPy = Join-Path $App '.venv\Scripts\python.exe'

Write-Output '=== PYTHON TESTS ==='
Push-Location $App
& $VenvPy -m unittest discover -s tests -v 2>&1 | Out-File (Join-Path $Out 'python-tests.log') -Encoding utf8
$pyCode = $LASTEXITCODE
Pop-Location
Write-Output "PYTHON_EXIT=$pyCode"

Write-Output '=== DOTNET BUILD ==='
& $Dotnet build (Join-Path $Pet '源码\奶蛙桌宠.csproj') -c Release -t:Rebuild -o (Join-Path $Pet '源码\_build') 2>&1 | Out-File (Join-Path $Out 'dotnet-build.log') -Encoding utf8
$buildCode = $LASTEXITCODE
Write-Output "BUILD_EXIT=$buildCode"

if ($buildCode -eq 0) {
    Copy-Item (Join-Path $Pet '源码\_build\奶蛙桌宠.exe') (Join-Path $Pet '奶蛙桌宠.exe') -Force

    Write-Output '=== PET SELF TEST ==='
    $SelfOut = Join-Path $Out 'pet-self-test'
    New-Item -ItemType Directory -Force -Path $SelfOut | Out-Null
    $proc = Start-Process -FilePath (Join-Path $Pet '奶蛙桌宠.exe') `
        -ArgumentList @('--self-test', $SelfOut) `
        -WorkingDirectory $Pet -Wait -PassThru
    Write-Output "SELFTEST_EXIT=$($proc.ExitCode)"

    Write-Output '=== BRIDGE SELF TEST ==='
    $BridgeOut = Join-Path $Out 'bridge-self-test'
    New-Item -ItemType Directory -Force -Path $BridgeOut | Out-Null
    $samples = Join-Path $Work 'protocol\samples'
    $bridge = Start-Process -FilePath (Join-Path $Pet '奶蛙桌宠.exe') `
        -ArgumentList @('--bridge-self-test', $samples, $BridgeOut) `
        -WorkingDirectory $Pet -Wait -PassThru
    Write-Output "BRIDGE_SELFTEST_EXIT=$($bridge.ExitCode)"
} else {
    Write-Output 'SELFTEST_EXIT=skipped'
    Write-Output 'BRIDGE_SELFTEST_EXIT=skipped'
}
Write-Output 'DONE'