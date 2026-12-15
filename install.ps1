# One-line install for Windows (PowerShell):
#   irm https://raw.githubusercontent.com/britexstudy-gif/wheel/main/install.ps1 | iex
# Uses uv or pipx when you have them, otherwise a private venv in ~\.wheel\venv. Needs Python 3.10+.
$ErrorActionPreference = "Stop"
$src = if ($env:WHEEL_SOURCE) { $env:WHEEL_SOURCE } else { "git+https://github.com/britexstudy-gif/wheel" }
$extra = if ($env:WHEEL_ARGS) { $env:WHEEL_ARGS -split " " } else { @() }

if (Get-Command uv -ErrorAction SilentlyContinue) {
    $how = "uv"; uv tool install --quiet --force $src
} elseif (Get-Command pipx -ErrorAction SilentlyContinue) {
    $how = "pipx"; pipx install --quiet --force $src
} else {
    $how = "venv"
    $py = $null
    foreach ($c in @("py", "python3.13", "python3.12", "python", "python3")) {
        if (Get-Command $c -ErrorAction SilentlyContinue) {
            & $c -c "import sys; sys.exit(sys.version_info < (3, 10))" 2>$null
            if ($LASTEXITCODE -eq 0) { $py = $c; break }
        }
    }
    if (-not $py) { Write-Host "wheel needs Python 3.10 or newer. Install it from https://www.python.org and run this again."; exit 1 }
    $venv = Join-Path $HOME ".wheel\venv"
    & $py -m venv $venv
    & (Join-Path $venv "Scripts\python.exe") -m pip install --quiet --disable-pip-version-check --upgrade $src
    $scripts = Join-Path $venv "Scripts"
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if (-not ($userPath -split ";" | Where-Object { $_ -eq $scripts })) {
        [Environment]::SetEnvironmentVariable("Path", "$userPath;$scripts", "User")
        Write-Host "Added $scripts to your PATH. Open a new terminal to use wheel."
    }
    $env:Path = "$env:Path;$scripts"
}

$localBin = Join-Path $HOME ".local\bin"
if ((Test-Path $localBin) -and -not (Get-Command wheel -ErrorAction SilentlyContinue)) {
    $env:Path = "$localBin;$env:Path"
}

wheel setup --installer $how @extra
