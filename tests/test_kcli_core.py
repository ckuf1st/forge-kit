import json
import sys
from pathlib import Path

import kcli_core
from kcli_core import build_command, get_tool, run_tool, tool_names


def test_tool_names():
    names = tool_names()
    assert len(names) == 6
    assert names == sorted(names)
    assert "budget" in names and "outliers" in names


def test_get_tool():
    assert get_tool("index")["script"] == "vault_index.py"
    assert len(get_tool("index")["template"]) == 3


def test_get_tool_desconhecido():
    import pytest
    with pytest.raises(KeyError):
        get_tool("nada")


def test_build_command(tmp_path):
    cmd = build_command("index", "/vault", "/out/r.json", tmp_path, python="py")
    assert cmd[0] == "py"
    assert cmd[1] == str(tmp_path / "vault_index.py")
    assert cmd[2:] == ["/vault", "--out", "/out/r.json"]


def test_build_command_outliers(tmp_path):
    cmd = build_command("outliers", "d.csv", "r.json", tmp_path)
    assert "valor" in cmd
    assert cmd[-2:] == ["--out", "r.json"]


def fake_script(tmp_path, body):
    p = tmp_path / "vault_index.py"
    p.write_text(body, encoding="utf-8")
    return str(p)


def test_run_tool_sucesso(tmp_path):
    fake_script(tmp_path, "import json; print(json.dumps({'total_notes': 3}))")
    r = run_tool("index", "vault", "out.json", tmp_path)
    assert r["ok"] is True
    assert r["exit"] == 0
    assert r["data"] == {"total_notes": 3}
    assert r["error"] is None
    assert r["tool"] == "index"


def test_run_tool_saida_nao_json(tmp_path):
    fake_script(tmp_path, "print('linha simples')")
    r = run_tool("index", "vault", "out.json", tmp_path)
    assert r["ok"] is True
    assert r["data"] == "linha simples"


def test_run_tool_falha(tmp_path):
    fake_script(tmp_path, "import sys; sys.stderr.write('quebrou'); sys.exit(4)")
    r = run_tool("index", "vault", "out.json", tmp_path)
    assert r["ok"] is False
    assert r["exit"] == 4
    assert "quebrou" in r["error"]


def test_run_tool_timeout(tmp_path):
    fake_script(tmp_path, "import time; time.sleep(5)")
    r = run_tool("index", "vault", "out.json", tmp_path, timeout=1)
    assert r["exit"] == 124
    assert r["error"] == "timeout"


def test_run_tool_script_ausente(tmp_path):
    r = run_tool("index", "vault", "out.json", tmp_path)
    assert r["exit"] == 127
    assert r["error"] == "script ausente"
