# Publish developer branch from staging
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
if (-not (Test-Path ".git")) { throw "Run git init / push main first (see GITHUB.md)" }
git checkout developer 2>$null
if ($LASTEXITCODE -ne 0) { git checkout -b developer }
Get-ChildItem "_developer_staging" -File | ForEach-Object { Copy-Item -Force $_.FullName (Join-Path $root $_.Name) }
git add PushbackColour.dll PushbackFacing.txt SidRouteCheck.txt Taxiways.txt PushPaths.txt README.txt version.json CarsonDebug.on
git status
git commit --trailer "Co-authored-by: Cursor <cursoragent@cursor.com>" -m "developer payload with CarsonDebug.on"
git push -u origin developer
