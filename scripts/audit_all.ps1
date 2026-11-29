$ErrorActionPreference = "Continue"
Set-Location (Join-Path $PSScriptRoot '..')
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"

$mods = @(
    @{ name = "vault_index";     out = "out";                },
    @{ name = "context_budget";  out = "out_context_budget";  },
    @{ name = "media_dedup";     out = "out_media_dedup";     },
    @{ name = "log_triage";      out = "out_log_triage";      },
    @{ name = "spec_check";      out = "out_spec_check";      },
    @{ name = "fix_links";       out = "out_fix_links";       },
    @{ name = "forge";           out = "out_forge";           },
    @{ name = "context_slim";    out = "out_context_slim";    },
    @{ name = "corpus_query";    out = "out_corpus_query";    }
)

Write-Output "===== AUDITORIA DOS PROGRAMAS GERADOS ====="
foreach ($m in $mods) {
    $env:PYTHONPATH = (Resolve-Path $m.out).Path
    python -m ruff check "$($m.out)/$($m.name).py" --output-format concise | Out-Null
    $r = $LASTEXITCODE
    $res = python -m pytest "tests/test_$($m.name).py" -q --tb=no --no-header -p no:cacheprovider 2>&1 | Select-Object -Last 1
    $p = $LASTEXITCODE
    Write-Output ("{0,-18} ruff={1} pytest={2}  {3}" -f $m.name, $r, $p, $res)
}

Write-Output "===== COMPILACAO DO PIPELINE ====="
$pipeline = @("gemini_bridge.py", "loop.py", "forge.py",
              "prepare_link_fix.py", "apply_link_fix.py", "show_plan.py",
              "test_slim_batch.py", "test_corpus_batch.py")
$bad = 0
foreach ($f in $pipeline) {
    python -m py_compile $f
    if ($LASTEXITCODE -ne 0) { $bad++; Write-Output "FALHOU: $f" }
}
Write-Output "pipeline: $($pipeline.Count - $bad)/$($pipeline.Count) compilados"
