$ErrorActionPreference = 'Stop'
$Src = '\\Mac\Home\Documents\naiwarongheban\merged\pet-src\源码\NaiwaDesktop'
$Dst = 'C:\Users\LOCAL_USER\work\merged\pet-src\源码\NaiwaDesktop'
$Files = @(
    'BubbleWindow.cs', 'PetWindow.cs', 'BridgeServer.cs', 'BridgeProtocol.cs',
    'BridgeSelfTest.cs', 'Settings.cs', 'Program.cs', 'Native.cs',
    'Tests.cs', 'Gesture.cs', 'CrowdWindow.cs', 'LayeredSurface.cs'
)
foreach ($file in $Files) {
    Copy-Item (Join-Path $Src $file) (Join-Path $Dst $file) -Force
}
Write-Output 'SYNCED'