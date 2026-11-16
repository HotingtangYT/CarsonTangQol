# One-shot CarsonVoice venv + deps install (called by CARSON TANG QOL when Voice bridge turns ON).
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

function Find-Python {
	$candidates = @(
		@{ File = 'py'; Args = @('-3') },
		@{ File = 'python'; Args = @() },
		@{ File = 'python3'; Args = @() }
	)
	foreach ($c in $candidates) {
		$cmd = Get-Command $c.File -ErrorAction SilentlyContinue
		if ($null -eq $cmd) { continue }
		return @{ Exe = $cmd.Source; Args = $c.Args }
	}
	return $null
}

$venvPy = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPy)) {
	$py = Find-Python
	if ($null -eq $py) {
		Write-Error 'No Python found (need py -3 or python on PATH).'
		exit 2
	}
	Write-Host "[CarsonVoice] creating .venv with $($py.Exe)…"
	$argList = @($py.Args + @('-m', 'venv', '.venv')) | Where-Object { $_ -ne $null -and $_ -ne '' }
	& $py.Exe @argList
	if (-not (Test-Path $venvPy)) {
		Write-Error 'venv create failed.'
		exit 3
	}
}

Write-Host '[CarsonVoice] pip install -r requirements.txt…'
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
	Write-Error 'pip install failed.'
	exit 4
}
Write-Host '[CarsonVoice] install OK.'
exit 0
