Set-Location (Join-Path $PSScriptRoot '..')
$mods = @(
    @{ n = "kcli_core"; s = "prompts/kcli_core_spec.md"; t = "tests/test_kcli_core.py" },
    @{ n = "kcli_format"; s = "prompts/kcli_format_spec.md"; t = "tests/test_kcli_format.py" },
    @{ n = "knowledge_cli"; s = "prompts/knowledge_cli_spec.md"; t = "tests/test_knowledge_cli.py" }
)
foreach ($m in $mods) {
    Write-Output "===== $($m.n) ====="
    python forge.py $m.s --tests $m.t --out "out_$($m.n)" --logs "logs_$($m.n)" --rounds 3
    Write-Output "===== $($m.n) exit=$LASTEXITCODE ====="
}
