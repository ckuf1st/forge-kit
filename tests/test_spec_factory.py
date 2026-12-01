import ast
import json
import subprocess
import sys
from pathlib import Path

import spec_factory
from spec_factory import (build_spec, build_tests, create_project,
                          normalize_task, preflight, slugify)


def test_normalize():
    assert normalize_task("  a   b  ") == "a b"
    assert normalize_task("x") == "x"


def test_normalize_vazio():
    import pytest
    with pytest.raises(ValueError):
        normalize_task("   ")


def test_slugify():
    assert slugify("Somar Valores 123!") == "somar_valores_123"
    assert slugify("") == "program"
    assert len(slugify("a" * 50)) <= 30


def test_build_spec():
    spec = build_spec("somar valores", "sales_report")
    assert spec.startswith("# spec.md")
    assert "sales_report.py" in spec
    assert "python sales_report.py" in spec
    assert "{" in spec and ":" in spec
    assert "FileNotFoundError" in spec or "ValueError" in spec
    assert "biblioteca padrão" in spec
    assert len(spec) >= 200


def test_build_tests():
    tests = build_tests("somar valores", "sales_report")
    assert "import pytest" in tests
    assert "from sales_report import" in tests
    assert "def test_" in tests


def test_preflight_sem_checker():
    r = preflight("qualquer", "qualquer")
    assert r == {"score": None, "ready": True, "issues": [], "tests": 0,
                 "weak_tests": []}


def test_preflight_com_checker():
    def checker(text):
        return {"score": 7, "issues": []}
    spec = build_spec("somar valores", "sales_report")
    tests = build_tests("somar valores", "sales_report")
    r = preflight(spec, tests, spec_checker=checker)
    assert r["score"] == 7
    assert r["ready"] is True
    assert r["tests"] >= 1
    assert r["weak_tests"] == []


def test_preflight_checker_baixo():
    def checker(text):
        return {"score": 2, "issues": ["sem CLI"]}
    r = preflight("x", "def test_x(): pass", spec_checker=checker, min_score=5)
    assert r["ready"] is False
    assert r["issues"] == ["sem CLI"]


def test_preflight_weak_tests():
    def checker(text):
        return {"score": 7, "issues": []}
    r = preflight("Escreva algo", "def test_zzz(): pass", spec_checker=checker)
    assert r["weak_tests"] == ["test_zzz"]
    assert r["ready"] is False


def test_create_project(tmp_path):
    r = create_project("somar valores", tmp_path)
    assert r["ready"] is True
    assert r["score"] is None
    assert r["issues"] == []
    assert r["preflight"]["skipped"] if "skipped" in r["preflight"] else True
    assert Path(r["spec_path"]).is_file()
    assert Path(r["test_path"]).name == "test_somar_valores.py"


def test_create_project_com_checker(tmp_path):
    def checker(text):
        return {"score": 7, "issues": []}
    r = create_project("somar valores", tmp_path, name="foo", spec_checker=checker)
    assert r["ready"] is True
    assert r["score"] == 7
    assert Path(r["test_path"]).name == "test_foo.py"
    assert r["preflight"]["tests"] >= 1


def test_create_project_checker_baixo(tmp_path):
    def checker(text):
        return {"score": 2, "issues": ["sem CLI"]}
    r = create_project("somar valores", tmp_path, spec_checker=checker)
    assert r["ready"] is False
    assert r["issues"] == ["sem CLI"]


def test_create_project_run_preflight(tmp_path):
    def checker(text):
        return {"score": 7, "issues": []}
    r = create_project("somar valores", tmp_path, spec_checker=checker,
                       run_preflight=True)
    assert r["preflight"]["ready"] is True


def test_cli(tmp_path):
    proc = subprocess.run([sys.executable, str(Path(spec_factory.__file__)),
                           "somar valores", "--out-dir", str(tmp_path)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    d = json.loads(proc.stdout)
    assert d["ready"] is True
    assert Path(d["spec_path"]).is_file()


def test_cli_com_checker(tmp_path):
    checker = tmp_path / "checker.py"
    checker.write_text("def check(text):\n    return {'score': 7, 'issues': []}\n",
                       encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(spec_factory.__file__)),
                           "somar valores", "--out-dir", str(tmp_path),
                           "--spec-check", str(checker), "--preflight"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    d = json.loads(proc.stdout)
    assert d["score"] == 7
    assert d["preflight"]["ready"] is True


def test_cli_checker_inexistente(tmp_path):
    proc = subprocess.run([sys.executable, str(Path(spec_factory.__file__)),
                           "somar valores", "--out-dir", str(tmp_path),
                           "--spec-check", str(tmp_path / "nada.py")],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode != 0


def test_cli_descricao_vazia(tmp_path):
    proc = subprocess.run([sys.executable, str(Path(spec_factory.__file__)),
                           "   ", "--out-dir", str(tmp_path)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode != 0
