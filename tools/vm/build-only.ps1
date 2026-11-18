$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:DOTNET_CLI_UI_LANGUAGE = 'en'
$env:DOTNET_NOLOGO = '1'

$UserHome = $env:USERPROFILE
if (-not $UserHome) { $UserHome = [Environment]::GetFolderPath('UserProfile') }
if (-not $UserHome) { $UserHome = 'C:\Users\LOCAL_USER' }

$Work = Join-Path $UserHome 'work\merged'
$Pet = Join-Path $Work 'pet-src'
$Dotnet = Join-Path $UserHome '.dotnet\dotnet.exe'

& $Dotnet build (Join-Path $Pet '源码\奶蛙桌宠.csproj') -c Release -t:Rebuild -o (Join-Path $Pet '源码\_build') 2>&1
exit $LASTEXITCODE