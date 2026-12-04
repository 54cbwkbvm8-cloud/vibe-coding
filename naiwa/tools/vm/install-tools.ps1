#requires -Version 5.1
$ErrorActionPreference = 'Stop'

# Installs exactly three tools from official sources into the current user profile.
# No PATH changes, no security setting changes, no other software.

$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }
$LocalAppData = $env:LOCALAPPDATA
if (-not $LocalAppData) { $LocalAppData = Join-Path $UserHome 'AppData\Local' }

$Root   = Join-Path $UserHome 'tools'
$Dl     = Join-Path $Root '_dl'
$HostDl = '\\Mac\Home\Documents\naiwarongheban\merged\vendor\tools'
New-Item -ItemType Directory -Force -Path $Dl | Out-Null

function Get-Official {
    param([string]$Url, [string]$OutFile)
    if (-not (Test-Path $OutFile)) {
        $hostCopy = Join-Path $HostDl (Split-Path $OutFile -Leaf)
        if (Test-Path $hostCopy) {
            Write-Output "COPY $hostCopy"
            Copy-Item -Path $hostCopy -Destination $OutFile -Force
        } else {
            Write-Output "DOWNLOAD $Url"
            & curl.exe -L --fail --retry 5 --retry-all-errors -o $OutFile $Url
            if ($LASTEXITCODE -ne 0) { throw "download failed: $Url" }
        }
    }
    Write-Output ("SIZE " + (Get-Item $OutFile).Length)
}

function Assert-Hash {
    param([string]$File, [string]$Algorithm, [string]$Expected)
    $actual = (Get-FileHash -Path $File -Algorithm $Algorithm).Hash.ToLower()
    Write-Output "$Algorithm $actual"
    if ($actual -ne $Expected.ToLower()) { throw "hash mismatch for $File" }
}

function Show-Signature {
    param([string]$File)
    $sig = Get-AuthenticodeSignature -FilePath $File
    Write-Output ("SIGNATURE " + $sig.Status + " | " + $sig.SignerCertificate.Subject)
}

# ---------------------------------------------------------------- Git
$GitUrl  = 'https://github.com/git-for-windows/git/releases/download/v2.56.1.windows.1/PortableGit-2.56.1-64-bit.7z.exe'
$GitFile = Join-Path $Dl 'PortableGit-2.56.1-64-bit.7z.exe'
$GitSha  = '9dd04a608ceb5f6ab32a73709e0ecb159d211da71b697c45ff81f6dd0c6b49c7'
Get-Official $GitUrl $GitFile
Assert-Hash $GitFile 'SHA256' $GitSha
Show-Signature $GitFile

$GitDir = Join-Path $Root 'PortableGit'
if (-not (Test-Path (Join-Path $GitDir 'cmd\git.exe'))) {
    Write-Output "EXTRACT $GitDir"
    & $GitFile "-o$GitDir" '-y' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'PortableGit extraction failed' }
}
Write-Output ('GIT ' + (& (Join-Path $GitDir 'cmd\git.exe') --version))

# ---------------------------------------------------------------- .NET SDK 8
$DotnetUrl  = 'https://builds.dotnet.microsoft.com/dotnet/Sdk/8.0.428/dotnet-sdk-8.0.428-win-x64.zip'
$DotnetFile = Join-Path $Dl 'dotnet-sdk-8.0.428-win-x64.zip'
$DotnetSha  = 'cce1dc5cfb2c5b73ddd9d3658f6009deb85be3a58dbec44a6dfe3910bb32b044ad2fc6bb28c77aded70c73270a204d207fe790dcb82ffca6c7b42c1335b51c21'
Get-Official $DotnetUrl $DotnetFile
Assert-Hash $DotnetFile 'SHA512' $DotnetSha

$DotnetDir = Join-Path $UserHome '.dotnet'
if (-not (Test-Path (Join-Path $DotnetDir 'dotnet.exe'))) {
    Write-Output "EXPAND $DotnetDir"
    Expand-Archive -Path $DotnetFile -DestinationPath $DotnetDir -Force
}
Write-Output ('DOTNET ' + (& (Join-Path $DotnetDir 'dotnet.exe') --version))

# ---------------------------------------------------------------- .NET SDK 10
# The pet project declares LangVersion 14.0. Roslyn in SDK 8 supports C# 12 only,
# so SDK 10 is installed for the actual build. SDK 8 is kept for reproduction.
$Dotnet10Url  = 'https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.404/dotnet-sdk-10.0.404-win-x64.zip'
$Dotnet10File = Join-Path $Dl 'dotnet-sdk-10.0.404-win-x64.zip'
$Dotnet10Sha  = '330ddd2665b43cd2e428216a0d8ea1ac7bb19b5434fdc530e62010dc3b52823a620bf95489d628e1ed6f5122401793ee4887cca4a019122361a1231497f632ee'
Get-Official $Dotnet10Url $Dotnet10File
Assert-Hash $Dotnet10File 'SHA512' $Dotnet10Sha

if (-not (Test-Path (Join-Path $DotnetDir 'sdk\10.0.404'))) {
    Write-Output "EXPAND SDK10 $DotnetDir"
    Expand-Archive -Path $Dotnet10File -DestinationPath $DotnetDir -Force
}
Write-Output 'SDKS:'
& (Join-Path $DotnetDir 'dotnet.exe') --list-sdks

# ---------------------------------------------------------------- Python 3.11
$PyUrl  = 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe'
$PyFile = Join-Path $Dl 'python-3.11.9-amd64.exe'
$PyMd5  = 'e8dcd502e34932eebcaf1be056d5cbcd'
Get-Official $PyUrl $PyFile
Assert-Hash $PyFile 'MD5' $PyMd5
Show-Signature $PyFile

$PyDir = Join-Path $LocalAppData 'Programs\Python\Python311'
if (-not (Test-Path (Join-Path $PyDir 'python.exe'))) {
    Write-Output "INSTALL $PyDir"
    $arguments = @(
        '/quiet',
        'InstallAllUsers=0',
        "TargetDir=$PyDir",
        'Include_pip=1',
        'Include_launcher=0',
        'PrependPath=0',
        'AssociateFiles=0',
        'Shortcuts=0',
        'Include_test=0'
    )
    $p = Start-Process -FilePath $PyFile -ArgumentList $arguments -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "Python installer exit code $($p.ExitCode)" }
}
Write-Output ('PYTHON ' + (& (Join-Path $PyDir 'python.exe') --version))

Write-Output 'DONE'