param(
    [Parameter(Mandatory)][string]$Workspace,
    [Parameter(Mandatory)][string]$PackageDirectory,
    [ValidateSet('M3','M4','M4.1')][string]$Phase='M3'
)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$base=Join-Path $Workspace ($Phase.ToLowerInvariant())
$dir=$PackageDirectory
$zip=@(Get-ChildItem -LiteralPath $dir -File -Filter '*.zip')
if($zip.Count -ne 1){throw 'Expected one verified production ZIP'}
$sha=(Get-Content -LiteralPath ($zip[0].FullName+'.sha256') -Encoding UTF8 -TotalCount 1).Substring(0,64)
if((Get-FileHash -LiteralPath $zip[0].FullName).Hash -ne $sha){throw 'ZIP integrity mismatch'}
$target=Join-Path $base ('中文路径-最终验收-'+[Guid]::NewGuid().ToString('n'))
Expand-Archive -LiteralPath $zip[0].FullName -DestinationPath $target
$root=Join-Path $target "奶蛙-$Phase-Windows-x64"
$payloads=0; $amd64=0
foreach($row in Get-Content -LiteralPath (Join-Path $root 'SHA256SUMS.txt') -Encoding UTF8){
    $hash,$filename=$row -split '  ',2
    if($hash -notmatch '^[a-f0-9]{64}$' -or $filename -match '^[\\/]|(^|[\\/])\.\.([\\/]|$)'){throw 'Invalid manifest record'}
    $asset=Join-Path $root $filename
    if((Get-FileHash -LiteralPath $asset).Hash -ne $hash){throw 'Payload checksum mismatch'}
    $payloads++
    if([IO.Path]::GetExtension($asset) -in @('.exe','.dll','.pyd')){
        $reader=[IO.BinaryReader]::new([IO.File]::OpenRead($asset))
        try{
            [void]$reader.BaseStream.Seek(0x3c,0)
            $offset=$reader.ReadInt32()
            [void]$reader.BaseStream.Seek($offset,0)
            if($reader.ReadUInt32() -ne 0x4550 -or $reader.ReadUInt16() -ne 0x8664){throw 'Asset is not AMD64'}
            [void]$reader.BaseStream.Seek($offset+24,0)
            if($reader.ReadUInt16() -ne 0x20b){throw 'Asset is not PE32+'}
            $amd64++
        } finally {$reader.Dispose()}
    }
}
if((Get-ChildItem -LiteralPath $root -Recurse -File).Count -ne ($payloads+2)){throw 'Unexpected extracted payload'}
$exe=Join-Path $root 'naiwa-modern.exe'
$worker=Join-Path $root 'sidecars\python\naiwa-ai.exe'
$hostHash=(Get-FileHash -LiteralPath $exe).Hash.ToLowerInvariant()
@{bundle=$root;image_sha256=$hostHash} | ConvertTo-Json -Compress | Set-Content -LiteralPath (Join-Path $base 'production-receipt.json') -Encoding UTF8
@{payloads=$payloads;amd64_pe32plus=$amd64;image_sha256=$hostHash;worker_sha256=(Get-FileHash -LiteralPath $worker).Hash.ToLowerInvariant();zip_sha256=$sha;version=(Get-Item -LiteralPath $exe).VersionInfo.FileVersion} | ConvertTo-Json -Compress
