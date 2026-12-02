param(
    [Parameter(Mandatory)][string]$Workspace,
    [switch]$Checks,
    [switch]$CompileOnly
)
$ErrorActionPreference = 'Stop'
$script:ScriptRoot = Split-Path -Parent $PSScriptRoot
$target = 'x86_64-pc-windows-msvc'
# Cargo build scripts and proc-macros are linked with the same x64 SDK as the app.
$env:RUSTUP_TOOLCHAIN = '1.100.1-x86_64-pc-windows-msvc'
$env:CARGO_INCREMENTAL = '0'
$env:CARGO_TERM_COLOR = 'never'
# Windows tooling can emit both backslash and slash spellings. Omit the actual
# developer profile from panic locations and from the linked PE's debug paths.
$profileRoot = [IO.Path]::GetFullPath($env:USERPROFILE)
$env:CARGO_ENCODED_RUSTFLAGS = @(
    "--remap-path-prefix=$profileRoot=/naiwa/build-user",
    "--remap-path-prefix=$($profileRoot.Replace('\','/'))=/naiwa/build-user",
    "--remap-path-prefix=\\?\$profileRoot=/naiwa/build-user"
) -join [char]31

$nodeRoot = Join-Path $Workspace 'toolchain\node\node-v24.22.3-win-arm64'
$env:CARGO_HOME = Join-Path $Workspace 'toolchain\cargo'
$env:RUSTUP_HOME = Join-Path $Workspace 'toolchain\rustup'
$env:CARGO_TARGET_DIR = Join-Path $Workspace 'target'
$env:PATH = "$nodeRoot;$(Join-Path $env:CARGO_HOME 'bin');$env:PATH"
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$deadline = [DateTime]::UtcNow.AddMinutes(16)
do {
    $vs = if (Test-Path $vswhere) {
        & $vswhere -products '*' -latest -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 Microsoft.VisualStudio.Component.Windows11SDK.26100 -property installationPath
    }
    if ($vs) { break }
    Start-Sleep -Seconds 5
} while ([DateTime]::UtcNow -lt $deadline)
if (!$vs) { throw 'Required signed MSVC and Windows SDK components are unavailable.' }
$vcvars = Join-Path $vs 'VC\Auxiliary\Build\vcvarsall.bat'
if (!(Test-Path $vcvars)) { throw 'MSVC environment script is unavailable.' }
Push-Location $script:ScriptRoot
try {
    $runner = Join-Path $Workspace 'm1-native-build.cmd'
    $stage = Join-Path $Workspace 'stage'
    if ($Checks) {
        $cmd = @"
@echo off
call "$vcvars" x64 || exit /b 1
cargo fmt --all --manifest-path src-tauri\Cargo.toml -- --check || exit /b 1
cargo clippy --locked --manifest-path src-tauri\Cargo.toml --target $target --release --features tauri/custom-protocol --all-targets -- -D warnings || exit /b 1
cargo test --locked --manifest-path src-tauri\Cargo.toml --target $target --release --features tauri/custom-protocol -- --test-threads=1 || exit /b 1
"@
    } else {
        $cmd = @"
@echo off
call "$vcvars" x64 || exit /b 1
where link.exe || exit /b 1
rustc -vV || exit /b 1
call npm.cmd run tauri -- build --target $target --no-bundle -- --locked || exit /b 1
"@
    }
    [IO.File]::WriteAllText($runner, $cmd, [Text.Encoding]::ASCII)
    $log = Join-Path $Workspace $(if ($Checks) { 'm1-rust-checks.log' } else { 'm1-release.log' })
    $previousErrorAction = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    & cmd.exe /d /c $runner *> $log
    $code = $LASTEXITCODE
    $ErrorActionPreference = $previousErrorAction
    Get-Content -LiteralPath $log -Tail 28
    if ($code -ne 0) { exit $code }
    if (!$Checks -and !$CompileOnly) {
        New-Item -ItemType Directory -Force $stage | Out-Null
        Copy-Item (Join-Path $env:CARGO_TARGET_DIR "$target\release\naiwa-modern.exe") $stage -Force
    }
} finally {
    Pop-Location
}
