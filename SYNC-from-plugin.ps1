$ErrorActionPreference = "Stop"
$plugin = "D:\Euroscope DEV\VHHH\Hong-Kong-Sector-Package\Data\Plugins\Carson QOL"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$files = @("PushbackColour.dll","PushbackFacing.txt","SidRouteCheck.txt","Taxiways.txt","PushPaths.txt","README.txt","version.json")
foreach ($f in $files) { Copy-Item -Force (Join-Path $plugin $f) (Join-Path $root $f) }
$dev = Join-Path $root "_developer_staging"
New-Item -ItemType Directory -Force -Path $dev | Out-Null
foreach ($f in $files) { Copy-Item -Force (Join-Path $root $f) (Join-Path $dev $f) }
Set-Content -LiteralPath (Join-Path $dev "CarsonDebug.on") -Value "Enable CarsonDebug.log" -Encoding ASCII
Write-Host "Synced payload from plugin folder into repo staging."
