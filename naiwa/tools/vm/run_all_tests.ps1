#requires -Version 5.1
param(
    [switch]$SkipBuild,
    [string]$OutDir
)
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
$Dotnet  = Join-Path $UserHome '.dotnet\dotnet.exe'
$VenvPy  = Join-Path $App '.venv\Scripts\python.exe'

if (-not $OutDir) {
    $Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $OutDir = Join-Path $Work "docs\baseline\run-all\$Stamp"
}
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$Summary = New-Object System.Collections.Generic.List[string]
function Say([string]$Line) { Write-Output $Line; $Summary.Add($Line) | Out-Null }

Say ("RUN_ALL " + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Say ("OUT " + $OutDir)

# --- 1. C# build ---
$buildCode = 0
if (-not $SkipBuild) {
    Say '=== BUILD ==='
    & $Dotnet build (Join-Path $Pet '源码\奶蛙桌宠.csproj') -c Release -t:Rebuild -o (Join-Path $Pet '源码\_build') 2>&1 |
        Out-File (Join-Path $OutDir 'dotnet-build.log') -Encoding utf8
    $buildCode = $LASTEXITCODE
    Say "BUILD_EXIT=$buildCode"
} else {
    Say 'BUILD=skipped'
}
$Exe = Join-Path $Pet '奶蛙桌宠.exe'
$BuiltExe = Join-Path $Pet '源码\_build\奶蛙桌宠.exe'
if ($buildCode -eq 0 -and (Test-Path $BuiltExe)) {
    Copy-Item $BuiltExe $Exe -Force
    Say 'EXE_COPIED=1'
} elseif (-not (Test-Path $Exe)) {
    Say 'EXE_MISSING=1'
}

# --- 2. Python tests ---
Say '=== PYTHON ==='
Push-Location $App
& $VenvPy -m unittest discover -s tests -v 2>&1 | Out-File (Join-Path $OutDir 'python-tests.log') -Encoding utf8
$pyCode = $LASTEXITCODE
Pop-Location
Say "PYTHON_EXIT=$pyCode"
$pyText = Get-Content (Join-Path $OutDir 'python-tests.log') -Raw
$m = [regex]::Match($pyText, 'Ran (\d+) tests?')
$pyRan = if ($m.Success) { [int]$m.Groups[1].Value } else { -1 }
$pf = [regex]::Match($pyText, 'FAILED \((failures=(\d+))?(, )?(errors=(\d+))?(, )?(skipped=(\d+))?\)')
$pyFail = if ($pf.Success -and $pf.Groups[2].Success) { [int]$pf.Groups[2].Value } else { 0 }
$pyErr  = if ($pf.Success -and $pf.Groups[5].Success) { [int]$pf.Groups[5].Value } else { 0 }
$pySkip = if ($pf.Success -and $pf.Groups[8].Success) { [int]$pf.Groups[8].Value } else { 0 }
if ($pyText -match '(?m)^OK') { $pyFail = 0; $pyErr = 0 }
Say "PYTHON_RAN=$pyRan FAIL=$pyFail ERROR=$pyErr SKIP=$pySkip"

# --- 3. Pet self test ---
Say '=== PET SELF TEST ==='
$SelfOut = Join-Path $OutDir 'pet-self-test'
New-Item -ItemType Directory -Force -Path $SelfOut | Out-Null
$selfCode = -1
if (Test-Path $Exe) {
    $proc = Start-Process -FilePath $Exe -ArgumentList @('--self-test', $SelfOut) -WorkingDirectory $Pet -Wait -PassThru
    $selfCode = $proc.ExitCode
}
Say "SELFTEST_EXIT=$selfCode"
$selfText = if (Test-Path (Join-Path $SelfOut 'self-test.txt')) { Get-Content (Join-Path $SelfOut 'self-test.txt') -Raw } else { '' }
$selfPass = ([regex]::Matches($selfText, '(?m)^PASS:')).Count
$selfFail = ([regex]::Matches($selfText, '(?m)^FAIL:')).Count
Say "SELFTEST_PASS=$selfPass FAIL=$selfFail"

# --- 4. Bridge self test ---
Say '=== BRIDGE SELF TEST ==='
$BridgeOut = Join-Path $OutDir 'bridge-self-test'
New-Item -ItemType Directory -Force -Path $BridgeOut | Out-Null
$bridgeCode = -1
if (Test-Path $Exe) {
    $samples = Join-Path $Work 'protocol\samples'
    $bproc = Start-Process -FilePath $Exe -ArgumentList @('--bridge-self-test', $samples, $BridgeOut) -WorkingDirectory $Pet -Wait -PassThru
    $bridgeCode = $bproc.ExitCode
}
Say "BRIDGE_EXIT=$bridgeCode"
$bridgeText = if (Test-Path (Join-Path $BridgeOut 'bridge-self-test.txt')) { Get-Content (Join-Path $BridgeOut 'bridge-self-test.txt') -Raw } else { '' }
$bridgePass = ([regex]::Matches($bridgeText, '(?m)^PASS:')).Count
$bridgeFail = ([regex]::Matches($bridgeText, '(?m)^FAIL:')).Count
Say "BRIDGE_PASS=$bridgePass FAIL=$bridgeFail"

# --- 5. Verdict ---
$green = ($buildCode -eq 0) -and ($pyCode -eq 0) -and ($pyRan -gt 0) -and ($pySkip -eq 0) -and
         ($selfCode -eq 0) -and ($selfFail -eq 0) -and ($selfPass -gt 0) -and
         ($bridgeCode -eq 0) -and ($bridgeFail -eq 0) -and ($bridgePass -gt 0)
if ($green) { Say 'RESULT=PASS' } else { Say 'RESULT=FAIL' }
$Summary | Out-File (Join-Path $OutDir 'SUMMARY.txt') -Encoding utf8
if ($green) { exit 0 } else { exit 1 }
