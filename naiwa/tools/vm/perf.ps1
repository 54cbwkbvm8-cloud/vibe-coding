$ErrorActionPreference = 'Continue'
$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }
$Work = Join-Path $UserHome 'work\merged'

function Measure-Idle([string]$Exe, [string]$WorkingDir, [string]$Label) {
    if (-not (Test-Path $Exe)) {
        Write-Output "$Label MISSING"
        return
    }
    $process = Start-Process -FilePath $Exe -WorkingDirectory $WorkingDir -PassThru
    Start-Sleep -Seconds 5
    $process.Refresh()
    $cpu1 = $process.TotalProcessorTime.TotalSeconds
    Start-Sleep -Seconds 60
    $process.Refresh()
    $cpu2 = $process.TotalProcessorTime.TotalSeconds
    $ws = [math]::Round($process.WorkingSet64 / 1MB, 1)
    $cores = [Environment]::ProcessorCount
    $corePercent = [math]::Round(($cpu2 - $cpu1) / 60.0 * 100.0, 2)
    $totalPercent = [math]::Round($corePercent / $cores, 2)
    Write-Output "$Label CPU_CORE_PERCENT=$corePercent CPU_TOTAL_PERCENT=$totalPercent WS_MB=$ws"
    Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
}

Measure-Idle (Join-Path $Work '_assets\奶蛙桌宠.exe') (Join-Path $Work '_assets') 'ORIGINAL'
Measure-Idle (Join-Path $Work 'pet-src\奶蛙桌宠.exe') (Join-Path $Work 'pet-src') 'NEW_STANDALONE'

# New build with the bridge server running but no client connected.
$newExe = Join-Path $Work 'pet-src\奶蛙桌宠.exe'
$process = Start-Process -FilePath $newExe -ArgumentList '--bridge' -WorkingDirectory (Join-Path $Work 'pet-src') -PassThru
Start-Sleep -Seconds 5
$process.Refresh()
$cpu1 = $process.TotalProcessorTime.TotalSeconds
Start-Sleep -Seconds 60
$process.Refresh()
$cpu2 = $process.TotalProcessorTime.TotalSeconds
$ws = [math]::Round($process.WorkingSet64 / 1MB, 1)
$corePercent = [math]::Round(($cpu2 - $cpu1) / 60.0 * 100.0, 2)
$totalPercent = [math]::Round($corePercent / [Environment]::ProcessorCount, 2)
Write-Output "NEW_BRIDGE_IDLE CPU_CORE_PERCENT=$corePercent CPU_TOTAL_PERCENT=$totalPercent WS_MB=$ws"
Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue