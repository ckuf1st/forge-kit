$ErrorActionPreference = "Continue"
Set-Location (Join-Path $PSScriptRoot '..')
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"

$mods = @(
    @{ name = "context_budget"; out = "out_context_budget"; test = "tests/test_context_budget.py" },
    @{ name = "media_dedup";    out = "out_media_dedup";    test = "tests/test_media_dedup.py" },
    @{ name = "log_triage";     out = "out_log_triage";     test = "tests/test_log_triage.py" },
    @{ name = "spec_check";     out = "out_spec_check";     test = "tests/test_spec_check.py" },
    @{ name = "fix_links";      out = "out_fix_links";      test = "tests/test_fix_links.py" }
)

Write-Output "===== VALIDACAO ====="
foreach ($m in $mods) {
    $env:PYTHONPATH = (Resolve-Path $m.out).Path
    python -m ruff check "$($m.out)/$($m.name).py" --output-format concise | Out-Null
    $r = $LASTEXITCODE
    python -m pytest $m.test -q --tb=short --no-header -p no:cacheprovider | Select-Object -Last 1
    $p = $LASTEXITCODE
    Write-Output "$($m.name): ruff=$r pytest=$p"
    Copy-Item "$($m.out)/$($m.name).py" "C:\Users\user\tools\$($m.name).py" -Force
}

Write-Output "===== SMOKE EM DADOS REAIS ====="
$env:PYTHONPATH = (Resolve-Path out_context_budget).Path
Write-Output "context_budget ->"; python out_context_budget\context_budget.py "$env:OBSIDIAN_VAULT"

$env:PYTHONPATH = (Resolve-Path out_media_dedup).Path
Write-Output "media_dedup (dry-run) ->"; python out_media_dedup\media_dedup.py "C:\Users\user\tools\gemini_bridge"

$env:PYTHONPATH = (Resolve-Path out_log_triage).Path
Write-Output "log_triage ->"; python out_log_triage\log_triage.py logs_context_budget\pytest_2.log

$env:PYTHONPATH = (Resolve-Path out_spec_check).Path
Write-Output "spec_check ->"; python out_spec_check\spec_check.py prompts\vault_index_spec.md

$env:PYTHONPATH = (Resolve-Path out_fix_links).Path
Write-Output "fix_links ->"; python out_fix_links\fix_links.py out\vault_index.json

Write-Output "===== ENTREGAS ====="
Get-ChildItem C:\Users\user\tools\*.py | Where-Object { $_.Name -in @("vault_index.py","context_budget.py","media_dedup.py","log_triage.py","spec_check.py","fix_links.py") } | Select-Object Name, Length
