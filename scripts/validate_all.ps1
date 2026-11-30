$ErrorActionPreference = "Continue"
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"

Write-Output "===== TESTES ====="
python -m pytest tests -q --tb=short --no-header -p no:cacheprovider
Write-Output "pytest=$LASTEXITCODE"

Write-Output "===== RUFF (E4,E7,E9,F,I,UP) ====="
python -m ruff check --select E4,E7,E9,F,I,UP pipeline tools setup.py
"ruff=$LASTEXITCODE"

Write-Output "===== COMPILACAO ====="
python -m compileall -q pipeline tools scripts
"compile=$LASTEXITCODE"
