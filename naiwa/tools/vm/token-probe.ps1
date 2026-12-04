$ErrorActionPreference = 'Continue'
$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }
$Pet = Join-Path $UserHome 'work\merged\pet-src'
$Exe = Join-Path $Pet '奶蛙桌宠.exe'
Copy-Item (Join-Path $Pet '源码\_build\奶蛙桌宠.exe') $Exe -Force
$Out = Join-Path $UserHome 'token-probe.txt'
Remove-Item $Out -Force -ErrorAction SilentlyContinue

$info = New-Object System.Diagnostics.ProcessStartInfo
$info.FileName = $Exe
$info.Arguments = '--token-probe "' + $Out + '"'
$info.UseShellExecute = $false
$info.RedirectStandardInput = $true
$info.CreateNoWindow = $true
$process = [System.Diagnostics.Process]::Start($info)
$process.StandardInput.WriteLine('abc1234567890')
$process.StandardInput.Close()
if (-not $process.WaitForExit(5000)) {
    Write-Output 'TIMEOUT'
    $process.Kill()
} else {
    Write-Output ('EXIT=' + $process.ExitCode)
}
if (Test-Path $Out) { Get-Content $Out -Raw } else { 'NO_RESULT' }