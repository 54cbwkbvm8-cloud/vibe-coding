#requires -Version 5.1
# Native tools (python, dotnet) write progress to stderr. With 'Stop',
# PowerShell 5.1 turns that into a terminating NativeCommandError, so keep
# 'Continue' here and check $LASTEXITCODE explicitly.
$ErrorActionPreference = 'Continue'

# Make native tools and PowerShell agree on UTF-8 so Chinese paths in the
# build log are not mangled.
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'

$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }

$Work = Join-Path $UserHome 'work\merged'
$App  = Join-Path $Work 'app'
$Pet  = Join-Path $Work 'pet-src'
$Out  = Join-Path $Work 'docs\baseline'
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$Dotnet = Join-Path $UserHome '.dotnet\dotnet.exe'
$VenvPy = Join-Path $App '.venv\Scripts\python.exe'

# 1. Python 自动测试
Write-Output '=== PYTHON TESTS ==='
Push-Location $App
& $VenvPy -m unittest discover -s tests -v 2>&1 | Out-File -FilePath (Join-Path $Out 'python-tests.log') -Encoding utf8
$pyCode = $LASTEXITCODE
Pop-Location
Write-Output "PYTHON_EXIT=$pyCode"

# 2. C# build (English UI so the log stays ASCII and readable)
Write-Output '=== DOTNET BUILD ==='
$env:DOTNET_CLI_UI_LANGUAGE = 'en'
$env:DOTNET_NOLOGO = '1'
& $Dotnet build (Join-Path $Pet '源码\奶蛙桌宠.csproj') -c Release -t:Rebuild -o (Join-Path $Pet '源码\_build') 2>&1 | Out-File -FilePath (Join-Path $Out 'dotnet-build.log') -Encoding utf8
$buildCode = $LASTEXITCODE
Write-Output "BUILD_EXIT=$buildCode"

# 3. 把 exe 放到素材同级目录，跑自检
if ($buildCode -eq 0) {
    Copy-Item (Join-Path $Pet '源码\_build\奶蛙桌宠.exe') (Join-Path $Pet '奶蛙桌宠.exe') -Force
    Write-Output '=== PET SELF TEST ==='
    $SelfOut = Join-Path $Out 'pet-self-test'
    New-Item -ItemType Directory -Force -Path $SelfOut | Out-Null
    # The pet is a WinExe: calling it with & returns immediately. Start-Process
    # -Wait gives a real exit code; the authoritative result is self-test.txt.
    $proc = Start-Process -FilePath (Join-Path $Pet '奶蛙桌宠.exe') `
        -ArgumentList @('--self-test', $SelfOut) `
        -WorkingDirectory $Pet -Wait -PassThru
    $selfCode = $proc.ExitCode
    Write-Output "SELFTEST_EXIT=$selfCode"
} else {
    Write-Output 'SELFTEST_EXIT=skipped'
}
Write-Output 'DONE'