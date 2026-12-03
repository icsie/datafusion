# Run from PowerShell: .\venv.ps1
# Dot-source to also retain this script's functions/variables: . .\venv.ps1
$ErrorActionPreference = 'Stop'
$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $venvPython)) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 -m venv (Join-Path $PSScriptRoot '.venv')
    } else {
        & python -m venv (Join-Path $PSScriptRoot '.venv')
    }
    if ($LASTEXITCODE -ne 0) {
        throw 'Failed to create .venv.'
    }
}

. (Join-Path $PSScriptRoot '.venv\Scripts\Activate.ps1')
& $venvPython -m pip install -r (Join-Path $PSScriptRoot 'requirements.txt')
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to install requirements.'
}
Write-Host 'Virtual environment is active. Run .\run.bat from the project directory to import CSV files.'
