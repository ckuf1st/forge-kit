import json
import subprocess
import sys
from pathlib import Path

import spec_check
from spec_check import check


GOOD = (
    "Escreva o arquivo app.py. Implemente uma funcao que retorne "
    "{'total': int, 'erros': list}. "
    "Trate ValueError para entrada inválida. "
    "Use apenas biblioteca padrão, sem dependencias. "
    "CLI: python app.py CAMINHO. "
    + ("texto descritivo " * 25)
)


def test_spec_boa():
    r = check(GOOD)
    assert r["score"] == 7
    assert r["passed"] is True
    assert r["issues"] == []


def test_spec_vazia():
    r = check("")
    assert r["score"] == 0
    assert r["passed"] is False
    assert len(r["issues"]) == 7


def test_penalidade_ambiguidade():
    r = check(GOOD + " Seja robusto e adequado, etc.")
    assert r["score"] == 4
    assert r["passed"] is False
    assert len(r["issues"]) >= 3


def test_score_nao_negativo():
    r = check("etc. robusto adequado melhor simples " * 5)
    assert r["score"] == 0


def test_max_e_estrutura():
    r = check(GOOD)
    assert r["max"] == 7
    assert set(r) == {"score", "max", "passed", "issues"}


def test_cli_aprovado(tmp_path):
    p = tmp_path / "spec.md"
    p.write_text(GOOD, encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(spec_check.__file__)), str(p)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["passed"] is True


def test_cli_reprovado(tmp_path):
    p = tmp_path / "spec.md"
    p.write_text("faça alguma coisa", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(spec_check.__file__)), str(p)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 1
    assert json.loads(proc.stdout)["passed"] is False


def test_cli_min_customizado(tmp_path):
    p = tmp_path / "spec.md"
    p.write_text("Escreva algo\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(spec_check.__file__)),
                           str(p), "--min", "1"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0
