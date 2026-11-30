import json
import subprocess
import sys
from pathlib import Path

import pipeline_digest
from pipeline_digest import digest, scan_runs


def make_run(root, name, meta=None, logs=None):
    out = root / f"out_{name}"
    out.mkdir(parents=True, exist_ok=True)
    if meta is not None:
        (out / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    if logs:
        ld = root / f"logs_{name}"
        ld.mkdir(parents=True, exist_ok=True)
        for fname, text in logs.items():
            (ld / fname).write_text(text, encoding="utf-8")
    return out


def test_scan_basico(tmp_path):
    make_run(tmp_path, "gemini_x", {
        "files": ["a.py", "b.py"], "chars": 100, "continues": 0,
        "elapsed_s": 12.5, "timestamp": "20261128_120000",
    }, {"pytest_1.log": "ruff: limpo\n11 passed in 1.2s\n"})
    runs = scan_runs(tmp_path)
    assert len(runs) == 1
    r = runs[0]
    assert r["provider"] == "gemini"
    assert r["files"] == 2
    assert r["tests_passed"] == 11
    assert r["tests_failed"] == 0
    assert r["err_files"] == 0
    assert r["ruff_auto"] == 0
    assert r["elapsed_s"] == 12.5


def test_providers(tmp_path):
    for name in ("chatgpt", "deepseek", "qwen"):
        make_run(tmp_path, name, {"timestamp": "20261128_120000"})
    assert {r["provider"] for r in scan_runs(tmp_path)} == {
        "chatgpt", "deepseek", "qwen"
    }


def test_soma_de_logs(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000"}, {
        "pytest_1.log": "1 failed, 2 passed in 0.5s\n",
        "pytest_2.log": "10 passed in 1.0s\n",
        "err_1.txt": "traceback\n",
        "err_2.txt": "traceback\n",
    })
    r = scan_runs(tmp_path)[0]
    assert r["tests_passed"] == 12
    assert r["tests_failed"] == 1
    assert r["err_files"] == 2


def test_ruff_contadores(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000"}, {
        "pytest_1.log": "ruff: 2 correcao(oes) automatica(s)\n"
                        "ruff: 3 linha(s) de problema\n"
                        "10 passed in 1s\n",
    })
    r = scan_runs(tmp_path)[0]
    assert r["ruff_auto"] == 1
    assert r["ruff_issues"] == 1


def test_ordem_por_timestamp(tmp_path):
    make_run(tmp_path, "b", {"timestamp": "20261128_130000"})
    make_run(tmp_path, "a", {"timestamp": "20261128_120000"})
    assert [r["name"] for r in scan_runs(tmp_path)] == ["a", "b"]


def test_sem_meta(tmp_path):
    make_run(tmp_path, "vazio")
    r = scan_runs(tmp_path)[0]
    assert r["files"] == 0
    assert r["chars"] == 0
    assert r["elapsed_s"] == 0


def test_digest(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000"},
             {"pytest_1.log": "5 passed in 1s\n"})
    d = digest(tmp_path)
    assert d["summary"] == {"runs": 1, "tests_passed": 5, "tests_failed": 0}


def test_latest_filtra_por_nome(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000"})
    make_run(tmp_path, "x", {"timestamp": "20261129_120000"})
    make_run(tmp_path, "y", {"timestamp": "20261128_130000"})
    r = digest(tmp_path, latest=True)
    assert len(r["runs"]) == 2
    assert [e["timestamp"] for e in r["runs"]] == [
        "20261128_130000", "20261129_120000"
    ]
    assert r["summary"]["runs"] == 2


def test_latest_summary_dos_selecionados(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000"},
             {"pytest_1.log": "20 passed in 1s\n"})
    make_run(tmp_path, "x", {"timestamp": "20261129_120000"},
             {"pytest_1.log": "10 passed, 1 failed in 1s\n"})
    r = digest(tmp_path, latest=True)
    assert r["summary"]["tests_passed"] == 10
    assert r["summary"]["tests_failed"] == 1


def test_latest_empate_pegha_ultimo(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000", "chars": 1})
    make_run(tmp_path, "x", {"timestamp": "20261128_120000", "chars": 2})
    assert digest(tmp_path, latest=True)["runs"][0]["chars"] == 2


def test_cli_latest(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000"})
    make_run(tmp_path, "x", {"timestamp": "20261129_120000"})
    proc = subprocess.run([sys.executable, str(Path(pipeline_digest.__file__)),
                           str(tmp_path), "--latest"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["runs"] == 1


def test_last_counts(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000"}, {
        "pytest_1.log": "20 passed in 1s\n",
        "pytest_2.log": "10 passed, 1 failed in 1s\n",
    })
    r = scan_runs(tmp_path)[0]
    assert (r["last_passed"], r["last_failed"]) == (10, 1)
    assert (r["tests_passed"], r["tests_failed"]) == (30, 1)


def test_final_summary(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000"}, {
        "pytest_1.log": "20 passed in 1s\n",
        "pytest_2.log": "10 passed, 1 failed in 1s\n",
    })
    r = digest(tmp_path, final=True)
    assert r["summary"]["tests_passed"] == 10
    assert r["summary"]["tests_failed"] == 1


def test_cli_final(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000"}, {
        "pytest_1.log": "20 passed in 1s\n",
        "pytest_2.log": "10 passed, 1 failed in 1s\n",
    })
    proc = subprocess.run([sys.executable, str(Path(pipeline_digest.__file__)),
                           str(tmp_path), "--final"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout) == {"runs": 1, "tests_passed": 10, "tests_failed": 1}


def test_raiz_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        digest(tmp_path / "nada")


def test_cli(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000"},
             {"pytest_1.log": "5 passed in 1s\n"})
    proc = subprocess.run([sys.executable, str(Path(pipeline_digest.__file__)), str(tmp_path)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["runs"] == 1


def test_cli_combina_latest_e_final(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000"}, {
        "pytest_1.log": "20 passed in 1s\n",
    })
    make_run(tmp_path, "x", {"timestamp": "20261129_120000"}, {
        "pytest_1.log": "10 passed, 1 failed in 1s\n",
    })
    proc = subprocess.run([sys.executable, str(Path(pipeline_digest.__file__)),
                           str(tmp_path), "--latest", "--final"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout) == {"runs": 1, "tests_passed": 10, "tests_failed": 1}


def test_cli_com_out(tmp_path):
    make_run(tmp_path, "x", {"timestamp": "20261128_120000"})
    dest = tmp_path / "d.json"
    proc = subprocess.run([sys.executable, str(Path(pipeline_digest.__file__)),
                           str(tmp_path), "--out", str(dest)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(dest.read_text(encoding="utf-8"))["summary"]["runs"] == 1
