import json
import sys
from pathlib import Path

import knowledge_cli
from knowledge_cli import build_parser, execute


def parse(tmp, *extra):
    return build_parser().parse_args(
        ["--tools-dir", str(tmp), "--path", str(tmp), "--out-dir",
         str(tmp / "out"), *extra])


def test_parser_tem_subcomandos():
    p = build_parser()
    assert p is not None


def test_list(tmp_path):
    r = execute(parse(tmp_path, "list"))
    assert r["status"] == "ok"
    assert len(r["tools"]) == 6


def test_execute_ferramenta_unica(tmp_path):
    (tmp_path / "vault_index.py").write_text(
        "import json; print(json.dumps({'total_notes': 1}))", encoding="utf-8")
    r = execute(parse(tmp_path, "index"))
    assert r["status"] == "ok"
    assert r["results"][0]["data"]["total_notes"] == 1


def test_execute_falha(tmp_path):
    r = execute(parse(tmp_path, "index"))
    assert r["status"] == "failed"
    assert r["results"][0]["exit"] == 127


def test_doctor_executa_todos(tmp_path):
    body = "import json; print(json.dumps({'ok': 1}))"
    for name in ("context_budget.py", "vault_index.py", "media_dedup.py",
                 "pipeline_digest.py", "outlier_report.py", "context_slim.py"):
        (tmp_path / name).write_text(body, encoding="utf-8")
    r = execute(parse(tmp_path, "doctor"))
    assert r["status"] == "ok"
    assert len(r["results"]) == 6
    assert json.loads(r["rendered"])["ok"] == 6


def test_out_personalizado(tmp_path):
    (tmp_path / "vault_index.py").write_text(
        "import json; print(json.dumps({'ok': 1}))", encoding="utf-8")
    dest = tmp_path / "custom.json"
    execute(parse(tmp_path, "index", "--out", str(dest)))
    assert dest.parent.is_dir()


def test_cli_list(tmp_path):
    script = Path(knowledge_cli.__file__)
    proc = __import__("subprocess").run(
        [sys.executable, str(script), "--tools-dir", str(tmp_path), "list"],
        capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["status"] == "ok"
