# Publish beta branch (Voice + debug log)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
git checkout beta 2>$null
if ($LASTEXITCODE -ne 0) { git checkout -b beta }
git add PushbackColour.dll PushbackFacing.txt SidRouteCheck.txt Taxiways.txt PushPaths.txt README.txt version.json CarsonDebug.on CarsonVoice GITHUB.md
git status
git commit --trailer "Co-authored-by: Cursor <cursoragent@cursor.com>" -m "beta: Voice PTT + CarsonDebug.on + CarsonVoice"
git push -u origin beta
