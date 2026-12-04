#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$Exe,
    [Parameter(Mandatory=$true)][string]$WorkDir,
    [Parameter(Mandatory=$true)][string]$OutDir,
    [int]$FastWatchdogMs = 300,
    [string]$Python = 'C:\Users\LOCAL_USER\work\merged\app\.venv\Scripts\python.exe',
    [string]$Probe = 'C:\Users\LOCAL_USER\work\merged\tools\vm\watchdog_test.py'
)
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
if (-not ('WinEnum' -as [type])) {
    Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class WinEnum {
    public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr lParam);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    public static int CountVisible(uint target) {
        int n = 0;
        EnumWindows(delegate(IntPtr h, IntPtr l) {
            uint pid;
            GetWindowThreadProcessId(h, out pid);
            if (pid == target && IsWindowVisible(h)) n++;
            return true;
        }, IntPtr.Zero);
        return n;
    }
}
"@
}
$log = 'C:\Users\LOCAL_USER\AppData\Local\NaiwaDesktopPet\bridge.log'
function Read-NewLog([long]$from) {
    if (-not (Test-Path $log)) { return @() }
    $stream = [IO.File]::Open($log, 'Open', 'Read', 'ReadWrite')
    try {
        if ($from -gt $stream.Length) { return @() }
        $stream.Seek($from, 'Begin') | Out-Null
        $reader = New-Object IO.StreamReader($stream)
        $text = $reader.ReadToEnd()
        $reader.Close()
        return @($text -split "`n" | Where-Object { $_.Trim().Length -gt 0 })
    } finally { $stream.Close() }
}
$lines = New-Object System.Collections.Generic.List[string]
function Say([string]$s) { Write-Output $s; $lines.Add($s) | Out-Null }

function New-Token([string]$path) {
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $t = (($bytes | ForEach-Object { $_.ToString('x2') }) -join '')
    [IO.File]::WriteAllText($path, $t + "`n", [Text.Encoding]::ASCII)
    return $t
}
function Run-Probe([int]$petPid, [string]$token, [string]$mode, [int]$waitMs, [string]$name) {
    $out = Join-Path $OutDir ($name + '.json')
    $p = Start-Process -FilePath $Python -ArgumentList @($Probe, '--pid', $petPid, '--token', $token, '--mode', $mode, '--wait-ms', $waitMs) -PassThru -RedirectStandardOutput $out -RedirectStandardError (Join-Path $OutDir ($name + '.err'))
    if (-not $p.WaitForExit(40000)) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue; Say ("PROBE $name TIMEOUT") }
    $text = if (Test-Path $out) { (Get-Content $out -Raw).Trim() } else { '' }
    Say ("PROBE " + $name + "=" + $text)
    return $p.ExitCode
}

# --- fast watchdog process ---
$tokenFile = Join-Path $OutDir 'token.stdin'
$token = New-Token $tokenFile
$before = if (Test-Path $log) { (Get-Item $log).Length } else { 0 }
$proc = Start-Process -FilePath $Exe -ArgumentList @('--bridge','--bridge-token-stdin','--capture-watchdog-ms', $FastWatchdogMs) -WorkingDirectory $WorkDir -PassThru -RedirectStandardInput $tokenFile
Start-Sleep -Seconds 3
Say ("WINDOWS_BEFORE=" + [WinEnum]::CountVisible([uint32]$proc.Id))
Run-Probe $proc.Id $token 'timeout' 3000 'fast-timeout' | Out-Null
Say ("WINDOWS_AFTER_TIMEOUT=" + [WinEnum]::CountVisible([uint32]$proc.Id))
$procLog = Read-NewLog $before
Say ("LOG_FAST_WATCHDOG=" + (($procLog | Where-Object { $_ -match 'capture_watchdog' }).Count))
Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
if (Test-Path $tokenFile) { Remove-Item $tokenFile -Force -ErrorAction SilentlyContinue }

# --- disconnect path on its own process ---
Start-Sleep -Seconds 1
$tokenFile3 = Join-Path $OutDir 'token3.stdin'
$token3 = New-Token $tokenFile3
$before3 = if (Test-Path $log) { (Get-Item $log).Length } else { 0 }
$proc3 = Start-Process -FilePath $Exe -ArgumentList @('--bridge','--bridge-token-stdin','--capture-watchdog-ms', $FastWatchdogMs) -WorkingDirectory $WorkDir -PassThru -RedirectStandardInput $tokenFile3
Start-Sleep -Seconds 3
Say ("WINDOWS_DISCONNECT_BEFORE=" + [WinEnum]::CountVisible([uint32]$proc3.Id))
Run-Probe $proc3.Id $token3 'disconnect' 3000 'fast-disconnect' | Out-Null
Start-Sleep -Milliseconds 1200
Say ("WINDOWS_AFTER_DISCONNECT=" + [WinEnum]::CountVisible([uint32]$proc3.Id))
$procLog3 = Read-NewLog $before3
Say ("LOG_FAST_DISCONNECT=" + (($procLog3 | Where-Object { $_ -match 'capture_restored_on_disconnect' }).Count))
Stop-Process -Id $proc3.Id -Force -ErrorAction SilentlyContinue
if (Test-Path $tokenFile3) { Remove-Item $tokenFile3 -Force -ErrorAction SilentlyContinue }

# --- default watchdog process (10 s) ---
Start-Sleep -Seconds 1
$tokenFile2 = Join-Path $OutDir 'token2.stdin'
$token2 = New-Token $tokenFile2
$before2 = if (Test-Path $log) { (Get-Item $log).Length } else { 0 }
$proc2 = Start-Process -FilePath $Exe -ArgumentList @('--bridge','--bridge-token-stdin') -WorkingDirectory $WorkDir -PassThru -RedirectStandardInput $tokenFile2
Start-Sleep -Seconds 3
Say ("WINDOWS_DEFAULT_BEFORE=" + [WinEnum]::CountVisible([uint32]$proc2.Id))
Run-Probe $proc2.Id $token2 'default' 13000 'default-timeout' | Out-Null
Say ("WINDOWS_DEFAULT_AFTER=" + [WinEnum]::CountVisible([uint32]$proc2.Id))
$procLog2 = Read-NewLog $before2
Say ("LOG_DEFAULT_WATCHDOG=" + (($procLog2 | Where-Object { $_ -match 'capture_watchdog' }).Count))
Stop-Process -Id $proc2.Id -Force -ErrorAction SilentlyContinue
if (Test-Path $tokenFile2) { Remove-Item $tokenFile2 -Force -ErrorAction SilentlyContinue }

$lines | Out-File (Join-Path $OutDir 'summary.txt') -Encoding utf8
