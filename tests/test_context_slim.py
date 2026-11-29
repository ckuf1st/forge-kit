import json
import subprocess
import sys
from pathlib import Path

import context_slim
from context_slim import analyze, slim, slim_file, verify


def test_remove_espacos_fim():
    assert slim("texto   \n") == "texto\n"


def test_colapsa_linhas_vazias():
    assert slim("# T   \n\n\n\ntexto   \n") == "# T\n\ntexto\n"


def test_codigo_fica_intacto():
    original = "```py\nx   \n```\n\n\nfim  \n"
    assert slim(original) == "```py\nx   \n```\n\nfim\n"


def test_frontmatter_preservado():
    assert slim("---\ntitle: X   \n---\ncorpo  \n") == "---\ntitle: X\n---\ncorpo\n"


def test_vazio():
    assert slim("") == ""
    assert slim("   \n\n  \n") == ""


def test_headings_e_links():
    original = "# Titulo   \n\nveja [[Nota|A]] e [[Outra]]   \n"
    r = verify(original, slim(original))
    assert r == {"ok": True, "headings": True, "links": True,
                 "code_blocks": True, "words": True}


def test_verify_detecta_perda():
    r = verify("a\nb\n", "a\n")
    assert r["words"] is False
    assert r["ok"] is False


def test_analyze():
    r = analyze("a   \n", "a\n")
    assert r == {"chars_before": 5, "chars_after": 2,
                 "tokens_before": 2, "tokens_after": 1,
                 "saved_tokens": 1, "saved_pct": 50.0}


def test_slim_file_dry_run(tmp_path):
    p = tmp_path / "a.md"
    p.write_text("texto   \n", encoding="utf-8")
    r = slim_file(p)
    assert r["changed"] is True
    assert p.read_text(encoding="utf-8") == "texto   \n"


def test_slim_file_apply(tmp_path):
    p = tmp_path / "a.md"
    p.write_text("texto   \n", encoding="utf-8")
    r = slim_file(p, dry_run=False)
    assert r["changed"] is True
    assert p.read_text(encoding="utf-8") == "texto\n"


def test_diretorio_filtra(tmp_path):
    (tmp_path / "a.md").write_text("x   \n", encoding="utf-8")
    (tmp_path / "b.bin").write_text("x   \n", encoding="utf-8")
    (tmp_path / ".oculto").mkdir()
    (tmp_path / ".oculto" / "c.md").write_text("x   \n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(context_slim.__file__)), str(tmp_path)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["files"] == 1


def test_cli_dry_run(tmp_path):
    p = tmp_path / "a.md"
    p.write_text("texto   \n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(context_slim.__file__)), str(p)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    d = json.loads(proc.stdout)
    assert d["changed"] == 1
    assert d["unsafe"] == 0
    assert p.read_text(encoding="utf-8") == "texto   \n"


def test_cli_limit(tmp_path):
    for n in ("a.md", "b.md"):
        (tmp_path / n).write_text("x   \n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(context_slim.__file__)),
                           str(tmp_path), "--limit", "1"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["files"] == 1


def test_cli_apply(tmp_path):
    p = tmp_path / "a.md"
    p.write_text("texto   \n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(context_slim.__file__)),
                           str(p), "--apply"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert p.read_text(encoding="utf-8") == "texto\n"


def test_caminho_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        slim_file(tmp_path / "nada.md")
