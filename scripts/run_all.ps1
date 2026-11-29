$ErrorActionPreference = "Continue"
Set-Location (Join-Path $PSScriptRoot '..')

$jobs = @(
    @{ name = "context_budget"; spec = "prompts/context_budget_spec.md";  test = "tests/test_context_budget.py" },
    @{ name = "media_dedup";    spec = "prompts/media_dedup_spec.md";     test = "tests/test_media_dedup.py" },
    @{ name = "log_triage";     spec = "prompts/log_triage_spec.md";      test = "tests/test_log_triage.py" },
    @{ name = "spec_check";     spec = "prompts/spec_check_spec.md";      test = "tests/test_spec_check.py" },
    @{ name = "fix_links";      spec = "prompts/fix_links_spec.md";       test = "tests/test_fix_links.py" }
)

$results = @()
foreach ($j in $jobs) {
    $out  = "out_$($j.name)"
    $logs = "logs_$($j.name)"
    Remove-Item -Recurse -Force $out, $logs -ErrorAction SilentlyContinue
    Write-Output "===== $($j.name) ====="
    python loop.py --spec $j.spec --tests $j.test --out $out --logs $logs --rounds 3 --settle 5 --timeout 300
    $code = $LASTEXITCODE
    $results += "$($j.name)=$code"
    Write-Output "===== $($j.name) exit=$code ====="
}

Write-Output "===== RESULTADOS ====="
$results | ForEach-Object { Write-Output $_ }
