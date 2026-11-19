#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$Name,
    [Parameter(Mandatory=$true)][string]$Exe,
    [Parameter(Mandatory=$true)][string]$WorkDir,
    [Parameter(Mandatory=$true)][string]$OutDir,
    [string[]]$PetArgs = @(),
    [int]$Seconds = 60,
    [int]$TailSeconds = 0,
    [switch]$UseToken,
    [switch]$BridgeMode,
    [switch]$WithClient,
    [string]$ClientPython = 'C:\Users\LOCAL_USER\work\merged\app\.venv\Scripts\python.exe',
    [string]$ClientScript = 'C:\Users\LOCAL_USER\work\merged\tools\vm\idle_client.py'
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

$bridgeLog = 'C:\Users\LOCAL_USER\AppData\Local\NaiwaDesktopPet\bridge.log'
$logBefore = if (Test-Path $bridgeLog) { (Get-Item $bridgeLog).Length } else { 0 }
$token = $null
$stdinFile = Join-Path $OutDir 'token.stdin'
if ($UseToken) {
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $token = (($bytes | ForEach-Object { $_.ToString('x2') }) -join '')
    [IO.File]::WriteAllText($stdinFile, $token + "`n", [Text.Encoding]::ASCII)
}

$startArgs = @{
    FilePath = $Exe
    WorkingDirectory = $WorkDir
    PassThru = $true
}
$effectiveArgs = $PetArgs
if ($BridgeMode) { $effectiveArgs = @('--bridge', '--bridge-token-stdin') }
if ($effectiveArgs.Count -gt 0) { $startArgs.ArgumentList = $effectiveArgs }
if ($UseToken) { $startArgs.RedirectStandardInput = $stdinFile }
$launch = [Diagnostics.Stopwatch]::StartNew()
$proc = Start-Process @startArgs
$launch.Stop()

$client = $null
$clientLog = Join-Path $OutDir 'client.log'
if ($WithClient) {
    Start-Sleep -Seconds 2
    $clientArgs = @($ClientScript, '--pid', $proc.Id, '--seconds', ($Seconds - 4))
    if ($token) { $clientArgs += @('--token', $token) }
    $client = Start-Process -FilePath $ClientPython -ArgumentList $clientArgs -PassThru -RedirectStandardOutput $clientLog -RedirectStandardError (Join-Path $OutDir 'client.err')
}

$rows = New-Object System.Collections.Generic.List[object]
$sw = [Diagnostics.Stopwatch]::StartNew()
$lastCpu = $null
$lastT = 0.0
$exitedAt = -1
$unresponsive = 0
$totalSeconds = $Seconds + $TailSeconds
$maxSamples = $totalSeconds + 15
for ($i = 0; $i -lt $maxSamples; $i++) {
    Start-Sleep -Milliseconds 1000
    $p = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue
    $t = $sw.Elapsed.TotalSeconds
    if (-not $p) { $exitedAt = $t; break }
    try { $p.Refresh() } catch { $exitedAt = $t; break }
    $cpu = $p.CPU
    $delta = 0.0
    if ($null -ne $lastCpu) { $delta = [math]::Max(0.0, $cpu - $lastCpu) }
    $dt = [math]::Max(0.001, $t - $lastT)
    $pct = if ($null -ne $lastCpu) { 100.0 * $delta / $dt } else { 0.0 }
    $responding = $true
    try { $responding = $p.Responding } catch { $responding = $false }
    if (-not $responding) { $unresponsive++ }
    $rows.Add([pscustomobject]@{
        t_sec = [math]::Round($t, 2)
        cpu_sec = [math]::Round($cpu, 3)
        cpu_pct_1core = [math]::Round($pct, 2)
        ws_mb = [math]::Round($p.WorkingSet64 / 1MB, 1)
        handles = $p.HandleCount
        threads = $p.Threads.Count
        windows = [WinEnum]::CountVisible([uint32]$proc.Id)
        responding = $responding
    })
    $lastCpu = $cpu
    $lastT = $t
    if ($sw.Elapsed.TotalSeconds -ge $totalSeconds) { break }
}
$sw.Stop()

$clientPings = 'n/a'
if ($client) {
    try { $client.WaitForExit(15000) | Out-Null } catch {}
    if (Test-Path $clientLog) {
        $m = Select-String -Path $clientLog -Pattern '^PINGS (\d+)' | Select-Object -Last 1
        if ($m) { $clientPings = $m.Matches[0].Groups[1].Value }
    }
}

$alive = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue
if ($alive) {
    Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 500
}
$stillAlive = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue

$rows | Export-Csv (Join-Path $OutDir 'samples.csv') -NoTypeInformation -Encoding utf8
$measured = @($rows | Where-Object { $_.t_sec -gt 2 })
$avgPct = if ($measured.Count -gt 0) { [math]::Round((($measured | Measure-Object cpu_pct_1core -Average).Average), 2) } else { -1 }
$maxPct = if ($measured.Count -gt 0) { [math]::Round((($measured | Measure-Object cpu_pct_1core -Maximum).Maximum), 2) } else { -1 }
$wsStart = if ($rows.Count -gt 0) { $rows[0].ws_mb } else { -1 }
$wsEnd = if ($rows.Count -gt 0) { $rows[$rows.Count - 1].ws_mb } else { -1 }
$wsMax = if ($rows.Count -gt 0) { ($rows | Measure-Object ws_mb -Maximum).Maximum } else { -1 }
$hStart = if ($rows.Count -gt 0) { $rows[0].handles } else { -1 }
$hEnd = if ($rows.Count -gt 0) { $rows[$rows.Count - 1].handles } else { -1 }
$tMax = if ($rows.Count -gt 0) { ($rows | Measure-Object threads -Maximum).Maximum } else { -1 }
$wMax = if ($rows.Count -gt 0) { ($rows | Measure-Object windows -Maximum).Maximum } else { -1 }
$wEnd = if ($rows.Count -gt 0) { $rows[$rows.Count - 1].windows } else { -1 }

$bridgeStarted = 0
if (Test-Path $bridgeLog) {
    try {
        $stream = [IO.File]::Open($bridgeLog, 'Open', 'Read', 'ReadWrite')
        if ($logBefore -le $stream.Length) {
            $stream.Seek($logBefore, 'Begin') | Out-Null
            $reader = New-Object IO.StreamReader($stream)
            $added = $reader.ReadToEnd()
            $reader.Close()
            $bridgeStarted = ([regex]::Matches($added, 'bridge_started')).Count
        } else { $stream.Close() }
    } catch {}
}
if (Test-Path $stdinFile) { Remove-Item $stdinFile -Force -ErrorAction SilentlyContinue }
$lines = @(
    "GROUP=$Name",
    "EXE=$Exe",
    "ARGS=$($effectiveArgs -join ' ')",
    "SECONDS=$Seconds",
    "LAUNCH_MS=$([math]::Round($launch.Elapsed.TotalMilliseconds))",
    "SAMPLES=$($rows.Count)",
    "AVG_CPU_PCT_1CORE=$avgPct",
    "MAX_CPU_PCT_1CORE=$maxPct",
    "WS_START_MB=$wsStart",
    "WS_END_MB=$wsEnd",
    "WS_MAX_MB=$wsMax",
    "HANDLES_START=$hStart",
    "HANDLES_END=$hEnd",
    "THREADS_MAX=$tMax",
    "WINDOWS_MAX=$wMax",
    "WINDOWS_END=$wEnd",
    "UNRESPONSIVE_SAMPLES=$unresponsive",
    "EXITED_AT=$exitedAt",
    "CLIENT_PINGS=$clientPings",
    "STILL_ALIVE_AFTER_STOP=$([bool]$stillAlive)",
    "BRIDGE_STARTED=$bridgeStarted",
    "TIMEOUT=$($rows.Count -ge $maxSamples)"
)
$lines | Out-File (Join-Path $OutDir 'summary.txt') -Encoding utf8
$lines | Write-Output
if ($exitedAt -ge 0) { exit 2 } else { exit 0 }
