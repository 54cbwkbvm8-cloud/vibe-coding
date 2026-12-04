#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$PetRoot,
    [Parameter(Mandatory=$true)][string]$OutDir,
    [string]$Samples = 'C:\Users\LOCAL_USER\work\merged\protocol\samples',
    [switch]$SkipBuild
)
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:DOTNET_CLI_UI_LANGUAGE = 'en'
$env:DOTNET_NOLOGO = '1'
$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }
$Dotnet = Join-Path $UserHome '.dotnet\dotnet.exe'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$code = 0
if (-not $SkipBuild) {
    & $Dotnet build (Join-Path $PetRoot '源码\奶蛙桌宠.csproj') -c Release -t:Rebuild -o (Join-Path $PetRoot '源码\_build') 2>&1 |
        Out-File (Join-Path $OutDir 'dotnet-build.log') -Encoding utf8
    $code = $LASTEXITCODE
}
Write-Output "BUILD_EXIT=$code"
$exe = Join-Path $PetRoot '奶蛙桌宠.exe'
if ($code -eq 0) { Copy-Item (Join-Path $PetRoot '源码\_build\奶蛙桌宠.exe') $exe -Force }

$selfOut = Join-Path $OutDir 'pet-self-test'
New-Item -ItemType Directory -Force -Path $selfOut | Out-Null
$p = Start-Process -FilePath $exe -ArgumentList @('--self-test', $selfOut) -WorkingDirectory $PetRoot -Wait -PassThru
Write-Output "SELFTEST_EXIT=$($p.ExitCode)"

$bridgeOut = Join-Path $OutDir 'bridge-self-test'
New-Item -ItemType Directory -Force -Path $bridgeOut | Out-Null
$b = Start-Process -FilePath $exe -ArgumentList @('--bridge-self-test', $Samples, $bridgeOut) -WorkingDirectory $PetRoot -Wait -PassThru
Write-Output "BRIDGE_EXIT=$($b.ExitCode)"
$bt = Join-Path $bridgeOut 'bridge-self-test.txt'
if (Test-Path $bt) {
    $text = Get-Content $bt -Raw
    Write-Output ("BRIDGE_PASS=" + ([regex]::Matches($text, '(?m)^PASS:')).Count)
    Write-Output ("BRIDGE_FAIL=" + ([regex]::Matches($text, '(?m)^FAIL:')).Count)
    Write-Output ("BRIDGE_RESULT=" + (($text -split "`n" | Where-Object { $_ -match '^RESULT:' }) -join ''))
}
