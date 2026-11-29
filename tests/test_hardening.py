from argparse import Namespace
from pathlib import Path

from loop import resolve_lint, run_pytest, security_scan


def write_py(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_bloqueia_import_subprocess(tmp_path):
    p = write_py(tmp_path, "a.py", "import subprocess\n")
    n, msg = security_scan([p])
    assert n == 1
    assert "subprocess" in msg


def test_bloqueia_eval(tmp_path):
    p = write_py(tmp_path, "a.py", "def f(x):\n    return eval(x)\n")
    n, msg = security_scan([p])
    assert n == 1
    assert "eval()" in msg


def test_bloqueia_rede(tmp_path):
    p = write_py(tmp_path, "a.py", "import socket\n")
    assert security_scan([p])[0] == 1


def test_permite_arquivos_e_delete(tmp_path):
    p = write_py(tmp_path, "a.py",
                 "from pathlib import Path\n"
                 "def f():\n    Path('x').write_text('a', encoding='utf-8')\n"
                 "    Path('x').unlink()\n")
    assert security_scan([p]) == (0, "")


def test_arquivo_limpo(tmp_path):
    p = write_py(tmp_path, "a.py", "def soma(a, b):\n    return a + b\n")
    assert security_scan([p]) == (0, "")


def test_ignora_nao_python(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("import subprocess\n", encoding="utf-8")
    assert security_scan([str(p)]) == (0, "")


def test_resolve_lint_corrige_imports(tmp_path):
    p = tmp_path / "a.py"
    p.write_text("import sys\nimport argparse\n\nprint(argparse, sys)\n", encoding="utf-8")
    code, rest, fixes = resolve_lint([str(p)])
    assert code == 0
    assert rest == ""
    assert fixes >= 1
    assert p.read_text(encoding="utf-8").startswith("import argparse")


def test_resolve_lint_arquivo_limpo(tmp_path):
    p = tmp_path / "a.py"
    p.write_text("x = 1\n", encoding="utf-8")
    code, rest, fixes = resolve_lint([str(p)])
    assert (code, fixes) == (0, 0)


def test_resolve_lint_sem_python(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("import sys\nimport argparse\n", encoding="utf-8")
    assert resolve_lint([str(p)]) == (None, "", 0)


def test_timeout_do_pytest(tmp_path):
    test = tmp_path / "test_lento.py"
    test.write_text("import time\n\ndef test_lento():\n    time.sleep(5)\n",
                    encoding="utf-8")
    args = Namespace(out=str(tmp_path), tests=str(test),
                     pytest_plugins=False, test_timeout=1)
    code, output = run_pytest(args)
    assert code == 124
    assert "TIMEOUT" in output
