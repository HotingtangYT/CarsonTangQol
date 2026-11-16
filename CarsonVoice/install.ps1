# CarsonVoice setup:
#  1) Prefer system Python -> .venv
#  2) Fallback: download official embeddable Python -> runtime\  (no user Python needed)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$log = Join-Path $PSScriptRoot 'install.log'
function Log([string]$msg) {
	$line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $msg
	Write-Host $line
	Add-Content -LiteralPath $log -Value $line -Encoding UTF8
}
'' | Set-Content -LiteralPath $log -Encoding UTF8
Log "CarsonVoice install start (cwd=$PWD)"

try {
	$machinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
	$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
	$env:Path = @($userPath, $machinePath, $env:Path) -join ';'
} catch {}

function Test-UsablePython([string]$exe) {
	if (-not (Test-Path $exe)) { return $false }
	if ($exe -match 'WindowsApps') { return $false }
	try {
		& $exe -c "import sys; print(sys.version)" | Out-Null
		return ($LASTEXITCODE -eq 0)
	} catch { return $false }
}

function Find-SystemPython {
	foreach ($c in @(
		@{ File = 'py'; Args = @('-3') },
		@{ File = 'python'; Args = @() },
		@{ File = 'python3'; Args = @() }
	)) {
		$cmd = Get-Command $c.File -ErrorAction SilentlyContinue
		if ($null -eq $cmd) { continue }
		if ($cmd.Source -match 'WindowsApps') { continue }
		if (Test-UsablePython $cmd.Source) {
			return @{ Exe = $cmd.Source; Args = $c.Args }
		}
	}
	$roots = @(
		"$env:LocalAppData\Programs\Python",
		"$env:ProgramFiles\Python*",
		"${env:ProgramFiles(x86)}\Python*"
	)
	foreach ($root in $roots) {
		$hit = Get-ChildItem $root -Recurse -Filter python.exe -ErrorAction SilentlyContinue |
			Where-Object { $_.FullName -notmatch 'WindowsApps|MySQL' } |
			Select-Object -First 1
		if ($hit -and (Test-UsablePython $hit.FullName)) {
			return @{ Exe = $hit.FullName; Args = @() }
		}
	}
	return $null
}

function Install-PortablePython {
	$runtime = Join-Path $PSScriptRoot 'runtime'
	$runtimePy = Join-Path $runtime 'python.exe'
	if (Test-UsablePython $runtimePy) {
		Log "portable runtime already present: $runtimePy"
		return $runtimePy
	}

	$ver = '3.12.7'
	$arch = if ([Environment]::Is64BitOperatingSystem) { 'amd64' } else { 'win32' }
	$zipName = "python-$ver-embed-$arch.zip"
	$url = "https://www.python.org/ftp/python/$ver/$zipName"
	$zipPath = Join-Path $PSScriptRoot $zipName

	Log "No system Python - downloading portable $zipName (fallback)..."
	Log "URL: $url"
	New-Item -ItemType Directory -Force -Path $runtime | Out-Null
	[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
	Invoke-WebRequest -Uri $url -OutFile $zipPath -UseBasicParsing
	Log 'extracting to runtime/'
	Expand-Archive -LiteralPath $zipPath -DestinationPath $runtime -Force
	Remove-Item -LiteralPath $zipPath -Force -ErrorAction SilentlyContinue

	# Enable site-packages for embeddable build
	$pth = Get-ChildItem $runtime -Filter 'python*._pth' | Select-Object -First 1
	if ($pth) {
		$raw = Get-Content -LiteralPath $pth.FullName
		$out = New-Object System.Collections.Generic.List[string]
		foreach ($line in $raw) {
			if ($line -match '^\s*#\s*import\s+site') {
				$out.Add('import site')
			} else {
				$out.Add($line)
			}
		}
		$hasSitePkg = $false
		$hasParent = $false
		foreach ($x in $out) {
			if ($x -eq 'Lib\site-packages') { $hasSitePkg = $true }
			if ($x -eq '..') { $hasParent = $true }
		}
		if (-not $hasSitePkg) {
			$out.Insert(1, 'Lib\site-packages')
		}
		# Parent = CarsonVoice\ so local modules (airlines.py, parser.py) import.
		if (-not $hasParent) {
			$out.Insert(1, '..')
		}
		$hasImportSite = $false
		foreach ($x in $out) {
			if ($x -match '^\s*import\s+site\s*$') { $hasImportSite = $true }
		}
		if (-not $hasImportSite) {
			$out.Add('import site')
		}
		Set-Content -LiteralPath $pth.FullName -Value $out -Encoding ASCII
	}
	New-Item -ItemType Directory -Force -Path (Join-Path $runtime 'Lib\site-packages') | Out-Null

	$getPip = Join-Path $runtime 'get-pip.py'
	Log 'bootstrapping pip (get-pip.py)...'
	Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile $getPip -UseBasicParsing
	# Must discard stdout or it pollutes the function return value ($rt = Install-PortablePython).
	& $runtimePy $getPip --no-warn-script-location *>$null
	Remove-Item $getPip -Force -ErrorAction SilentlyContinue

	if (-not (Test-UsablePython $runtimePy)) {
		throw 'Portable Python download/extract failed.'
	}
	Log "portable Python ready: $runtimePy"
	# Write-Output only the path (no other success-stream noise).
	Write-Output -InputObject $runtimePy
}

function Ensure-Deps([string]$pyExe) {
	if ([string]::IsNullOrWhiteSpace($pyExe) -or -not (Test-Path -LiteralPath $pyExe)) {
		throw "Ensure-Deps: invalid python exe: $pyExe"
	}
	Log "pip install -r requirements.txt ($pyExe)"
	& $pyExe -m pip install --upgrade pip
	if ($LASTEXITCODE -ne 0) { throw 'pip upgrade failed.' }
	& $pyExe -m pip install -r (Join-Path $PSScriptRoot 'requirements.txt')
	if ($LASTEXITCODE -ne 0) {
		throw 'pip install failed (need internet for Whisper deps).'
	}
}

$venvPy = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$runtimePy = Join-Path $PSScriptRoot 'runtime\python.exe'

try {
	if (Test-UsablePython $venvPy) {
		Log 'using existing .venv'
		Ensure-Deps $venvPy
	} elseif (Test-UsablePython $runtimePy) {
		Log 'using existing portable runtime'
		Ensure-Deps $runtimePy
	} else {
		$sys = Find-SystemPython
		if ($null -ne $sys) {
			Log "creating .venv with $($sys.Exe)"
			$argList = @($sys.Args + @('-m', 'venv', '.venv')) | Where-Object { $_ -ne $null -and $_ -ne '' }
			& $sys.Exe @argList
			if (-not (Test-UsablePython $venvPy)) { throw 'venv create failed.' }
			Ensure-Deps $venvPy
		} else {
			# Select-Object -Last 1: defend against any accidental success-stream noise.
			$rt = Install-PortablePython | Select-Object -Last 1
			Ensure-Deps ([string]$rt)
		}
	}
	Log 'install OK.'
	exit 0
} catch {
	$err = $_.Exception.Message
	Log ('ERROR: ' + $err)
	exit 1
}
