#requires -Version 5.1
param(
    [Parameter(Mandatory=$true)][string]$Name,
    [Parameter(Mandatory=$true)][string]$Exe,
    [Parameter(Mandatory=$true)][string]$WorkDir,
    [Parameter(Mandatory=$true)][string]$OutDir,
    [int]$Seconds = 120,
    [string]$ClientScript = 'C:\Users\LOCAL_USER\work\merged\tools\vm\stream_client.py',
    [string]$ClientPython = 'C:\Users\LOCAL_USER\work\merged\app\.venv\Scripts\python.exe'
)
$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

if (-not ('GuiRes' -as [type])) {
    Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class GuiRes {
    [DllImport("kernel32.dll", SetLastError=true)] static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
    [DllImport("user32.dll")] static extern uint GetGuiResources(IntPtr hProcess, uint flags);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    public static int Query(int pid, uint flags) {
        IntPtr h = OpenProcess(0x0400, false, pid);
        if (h == IntPtr.Zero) return -1;
        uint n = GetGuiResources(h, flags);
        CloseHandle(h);
        return (int)n;
    }
    public static int Gdi(int pid) { return Query(pid, 0); }
    public static int User(int pid) { return Query(pid, 1); }
}
"@
}

$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$token = (($bytes | ForEach-Object { $_.ToString('x2') }) -join '')
$stdinFile = Join-Path $OutDir 'token.stdin'
[IO.File]::WriteAllText($stdinFile, $token + "`n", [Text.Encoding]::ASCII)

$proc = Start-Process -FilePath $Exe -ArgumentList @('--bridge','--bridge-token-stdin') -WorkingDirectory $WorkDir -PassThru -RedirectStandardInput $stdinFile
Start-Sleep -Seconds 2
$client = Start-Process -FilePath $ClientPython -ArgumentList @($ClientScript, '--pid', $proc.Id, '--token', $token, '--seconds', ($Seconds - 6)) -PassThru -RedirectStandardOutput (Join-Path $OutDir 'client.log') -RedirectStandardError (Join-Path $OutDir 'client.err')
if (Test-Path $stdinFile) { Remove-Item $stdinFile -Force -ErrorAction SilentlyContinue }

$totalSeconds = $Seconds
$csv = Join-Path $OutDir 'gdi.csv'
'"t_sec","gdi","user","ws_mb","handles","threads"' | Out-File $csv -Encoding utf8
$sw = [Diagnostics.Stopwatch]::StartNew()
$exitedAt = -1
$rows = 0
$i = 0
$maxIterations = $totalSeconds * 3
while ($sw.Elapsed.TotalSeconds -lt $totalSeconds -and $i -lt $maxIterations) {
    Start-Sleep -Milliseconds 1000
    $i++
    if (($i % 5) -ne 0) { continue }
    $p = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue
    if (-not $p) { $exitedAt = $sw.Elapsed.TotalSeconds; break }
    try { $p.Refresh() } catch { $exitedAt = $sw.Elapsed.TotalSeconds; break }
    $row = [pscustomobject]@{
        t_sec = [math]::Round($sw.Elapsed.TotalSeconds, 1)
        gdi = [GuiRes]::Gdi($proc.Id)
        user = [GuiRes]::User($proc.Id)
        ws_mb = [math]::Round($p.WorkingSet64 / 1MB, 1)
        handles = $p.HandleCount
        threads = $p.Threads.Count
    }
    $row | ConvertTo-Csv -NoTypeInformation | Select-Object -Skip 1 | Add-Content $csv -Encoding utf8
    $rows++
}
$sw.Stop()
if ($client) {
    try {
        if (-not $client.WaitForExit(5000)) {
            Stop-Process -Id $client.Id -Force -ErrorAction SilentlyContinue
        }
    } catch {}
}
$p = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue
if ($p) { Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue; Start-Sleep -Milliseconds 500 }
$data = @(Import-Csv $csv)
$clientLine = 'n/a'
$log = Join-Path $OutDir 'client.log'
if (Test-Path $log) {
    $raw = Get-Content $log -Raw
    if ($raw) { $clientLine = $raw.Trim().Replace("`r", "").Replace("`n", " | ") }
}
$g0 = if ($data.Count) { $data[0].gdi } else { -1 }
$g1 = if ($data.Count) { $data[$data.Count-1].gdi } else { -1 }
$gmax = if ($data.Count) { ($data | Measure-Object gdi -Maximum).Maximum } else { -1 }
$u0 = if ($data.Count) { $data[0].user } else { -1 }
$u1 = if ($data.Count) { $data[$data.Count-1].user } else { -1 }
$w0 = if ($data.Count) { $data[0].ws_mb } else { -1 }
$w1 = if ($data.Count) { $data[$data.Count-1].ws_mb } else { -1 }
$h0 = if ($data.Count) { $data[0].handles } else { -1 }
$h1 = if ($data.Count) { $data[$data.Count-1].handles } else { -1 }
$lines = @(
    "GROUP=$Name",
    "SECONDS=$Seconds",
    "SAMPLES=$($data.Count)",
    "GDI_START=$g0",
    "GDI_END=$g1",
    "GDI_MAX=$gmax",
    "USER_START=$u0",
    "USER_END=$u1",
    "WS_START_MB=$w0",
    "WS_END_MB=$w1",
    "HANDLES_START=$h0",
    "HANDLES_END=$h1",
    "EXITED_AT=$exitedAt",
    "CLIENT=$clientLine"
)
$lines | Out-File (Join-Path $OutDir 'summary.txt') -Encoding utf8
$lines | Write-Output
if ($exitedAt -ge 0) { exit 2 } else { exit 0 }
