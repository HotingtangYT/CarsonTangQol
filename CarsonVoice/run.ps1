# CarsonVoice launcher (visible PowerShell). Uses .venv or portable runtime/.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

try {
	$machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
	$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
	$env:Path = @($userPath, $machinePath, $env:Path) -join ';'
} catch {}

function Resolve-CarsonPython {
	$venvPy = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
	$runtimePy = Join-Path $PSScriptRoot 'runtime\python.exe'
	if (Test-Path $venvPy) { return $venvPy }
	if (Test-Path $runtimePy) { return $runtimePy }
	return $null
}

$py = Resolve-CarsonPython
if (-not $py) {
	Write-Host 'No Python runtime yet - running install.ps1 (may download portable Python)...'
	& (Join-Path $PSScriptRoot 'install.ps1')
	$py = Resolve-CarsonPython
	if (-not $py) {
		Write-Host 'Install failed. See install.log'
		Write-Host 'Press Enter to close.'
		[void][Console]::ReadLine()
		exit 1
	}
}

Write-Host "Using: $py"
Write-Host 'Starting CarsonVoice (hold Right Ctrl to talk). Ctrl+C to quit.'
Write-Host 'keyboard hook may need Administrator on some PCs.'
& $py 'main.py'
$code = $LASTEXITCODE
if ($code -ne 0) {
	Write-Host "CarsonVoice exited with code $code"
	Write-Host 'Press Enter to close.'
	[void][Console]::ReadLine()
}
exit $code
