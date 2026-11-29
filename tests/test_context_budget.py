import json
import subprocess
import sys
from pathlib import Path

import context_budget
from context_budget import analyze, estimate


def make(tmp, rel, text):
    p = tmp / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_estimate():
    assert estimate("") == 0
    assert estimate("abcd") == 1
    assert estimate("abcde") == 2


def test_arquivo_unico(tmp_path):
    p = make(tmp_path, "a.py", "linha1\nlinha2\n")
    r = analyze(p)
    assert r["summary"]["files"] == 1
    assert r["items"][0]["path"] == "a.py"
    assert r["items"][0]["chars"] == 13
    assert r["items"][0]["lines"] == 2


def test_ignora_extensoes_e_ocultos(tmp_path):
    make(tmp_path, "a.md", "a\n")
    make(tmp_path, "b.bin", "b\n")
    make(tmp_path, ".oculto/c.md", "c\n")
    make(tmp_path, "node_modules/d.py", "d\n")
    r = analyze(tmp_path)
    assert r["summary"]["files"] == 1
    assert r["items"][0]["path"] == "a.md"


def test_ordem_por_tokens(tmp_path):
    make(tmp_path, "pequeno.py", "x\n")
    make(tmp_path, "grande.py", "a" * 400 + "\n")
    r = analyze(tmp_path)
    assert [i["path"] for i in r["items"]] == ["grande.py", "pequeno.py"]


def test_flag_limite(tmp_path):
    make(tmp_path, "a.py", "a" * 40)
    assert analyze(tmp_path, limit=5)["items"][0]["flag"] is True
    assert analyze(tmp_path, limit=500)["items"][0]["flag"] is False


def test_diretorio_vazio(tmp_path):
    r = analyze(tmp_path)
    assert r == {"items": [], "summary": {"files": 0, "tokens": 0, "flagged": 0}}


def test_caminho_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        analyze(tmp_path / "nada")


def test_cli_resumo(tmp_path):
    make(tmp_path, "a.py", "x\n")
    proc = subprocess.run([sys.executable, str(Path(context_budget.__file__)), str(tmp_path)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["files"] == 1


def test_cli_com_out(tmp_path):
    make(tmp_path, "a.py", "x\n")
    dest = tmp_path / "r.json"
    proc = subprocess.run([sys.executable, str(Path(context_budget.__file__)),
                           str(tmp_path), "--out", str(dest)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(dest.read_text(encoding="utf-8"))["summary"]["files"] == 1
