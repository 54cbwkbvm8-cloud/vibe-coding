#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$Exe,
    [Parameter(Mandatory=$true)][string]$WorkDir,
    [Parameter(Mandatory=$true)][string]$OutDir,
    [string]$Theme = 'light',
    [string[]]$Scenarios = @('above','below','edge','scale','long','streaming'),
    [string]$Color = '#2E5E4E',
    [string]$Python = 'C:\Users\LOCAL_USER\work\merged\app\.venv\Scripts\python.exe',
    [string]$Control = 'C:\Users\LOCAL_USER\work\merged\tools\vm\scenarios.py',
    [string]$Backdrop = 'C:\Users\LOCAL_USER\work\merged\tools\vm\backdrop.ps1'
)
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$bg = Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File', $Backdrop, '-Color', $Color, '-Seconds', 240) -PassThru
Start-Sleep -Seconds 2

$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$token = (($bytes | ForEach-Object { $_.ToString('x2') }) -join '')
$stdin = Join-Path $OutDir 'token.stdin'
[IO.File]::WriteAllText($stdin, $token + "`n", [Text.Encoding]::ASCII)
$pet = Start-Process -FilePath $Exe -ArgumentList @('--bridge','--bridge-token-stdin') -WorkingDirectory $WorkDir -PassThru -RedirectStandardInput $stdin
Start-Sleep -Seconds 3
Write-Output ("PET_PID=" + $pet.Id)

foreach ($scenario in $Scenarios) {
    $out = Join-Path $OutDir ("shot-" + $scenario)
    & $Python $Control --pid $pet.Id --token $token --out $out --scenario $scenario --theme $Theme 2>&1
    Write-Output ("SCENARIO " + $scenario + " EXIT=" + $LASTEXITCODE)
    Start-Sleep -Milliseconds 600
}

Stop-Process -Id $pet.Id -Force -ErrorAction SilentlyContinue
if ($bg) { Stop-Process -Id $bg.Id -Force -ErrorAction SilentlyContinue }
if (Test-Path $stdin) { Remove-Item $stdin -Force -ErrorAction SilentlyContinue }
Write-Output 'DONE'
