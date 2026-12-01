import json
import subprocess
import sys
from pathlib import Path

import link_fixer
from link_fixer import apply_plan, load_index, plan_fixes


def write_index(tmp, notes):
    p = tmp / "index.json"
    p.write_text(json.dumps({"notes": notes}, ensure_ascii=False), encoding="utf-8")
    return p


def test_load_index(tmp_path):
    p = write_index(tmp_path, [])
    assert load_index(p) == {"notes": []}


def test_load_index_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        load_index(tmp_path / "nada.json")


def test_plan_fixes_basico():
    index = {"notes": [
        {"path": "A.md", "broken_links": ["Beeta"]},
        {"path": "Beta.md", "broken_links": []},
    ]}
    plan = plan_fixes(index, min_ratio=0.7)
    assert plan["summary"]["notes"] == 1
    assert plan["summary"]["broken"] == 1
    assert plan["summary"]["planned"] == 1
    assert plan["summary"]["skipped"] == 0
    item = (plan.get("items") or plan.get("suggestions"))[0]
    assert item["note"] == "A.md"
    assert item["broken"] == "Beeta"
    assert item["target"].lower() == "beta"
    assert item["ratio"] >= 0.7


def test_plan_fixes_ignora_fraco():
    index = {"notes": [
        {"path": "A.md", "broken_links": ["zzzzzz"]},
        {"path": "Beta.md", "broken_links": []},
    ]}
    plan = plan_fixes(index, min_ratio=0.84)
    assert plan["summary"]["planned"] == 0
    assert plan["summary"]["skipped"] == 1


def test_plan_fixes_ordem():
    index = {"notes": [
        {"path": "B.md", "broken_links": ["Alphaa"]},
        {"path": "A.md", "broken_links": ["Gammaa", "Betaa"]},
        {"path": "Alpha.md", "broken_links": []},
        {"path": "Beta.md", "broken_links": []},
        {"path": "Gamma.md", "broken_links": []},
    ]}
    plan = plan_fixes(index, min_ratio=0.7)
    items = plan.get("items") or plan.get("suggestions")
    keys = [(i["note"], i["broken"]) for i in items]
    assert keys == sorted(keys)


def test_apply_plan_substitui_e_backup(tmp_path):
    note = tmp_path / "A.md"
    note.write_text("Veja [[Beeta]] e [[Beeta|apelido]].", encoding="utf-8")
    backup = tmp_path / "bk"
    plan = {"items": [{"note": "A.md", "broken": "Beeta", "target": "Beta", "ratio": 0.9}]}
    r = apply_plan(plan, tmp_path, backup_dir=backup, dry_run=False)
    assert r["count"] == 1
    assert "A.md" in r["changed"]
    assert r["dry_run"] is False
    assert r["backup_dir"] == str(backup)
    txt = note.read_text(encoding="utf-8")
    assert "[[Beta]]" in txt
    assert "[[Beta|apelido]]" in txt
    assert (backup / "A.md").read_text(encoding="utf-8") == "Veja [[Beeta]] e [[Beeta|apelido]]."


def test_apply_plan_dry_run(tmp_path):
    note = tmp_path / "A.md"
    original = "Veja [[Beeta]]."
    note.write_text(original, encoding="utf-8")
    plan = {"items": [{"note": "A.md", "broken": "Beeta", "target": "Beta", "ratio": 0.9}]}
    r = apply_plan(plan, tmp_path, backup_dir=tmp_path / "bk", dry_run=True)
    assert r["dry_run"] is True
    assert r["count"] == 1
    assert note.read_text(encoding="utf-8") == original
    assert not (tmp_path / "bk").exists()


def test_apply_plan_sem_backup(tmp_path):
    note = tmp_path / "A.md"
    note.write_text("Veja [[Beeta]].", encoding="utf-8")
    plan = {"items": [{"note": "A.md", "broken": "Beeta", "target": "Beta", "ratio": 0.9}]}
    r = apply_plan(plan, tmp_path, backup_dir=None, dry_run=False)
    assert r["backup_dir"] is None
    assert "[[Beta]]" in note.read_text(encoding="utf-8")


def test_cli_plan(tmp_path):
    idx = write_index(tmp_path, [
        {"path": "A.md", "broken_links": ["Beeta"]},
        {"path": "Beta.md", "broken_links": []},
    ])
    proc = subprocess.run([sys.executable, str(Path(link_fixer.__file__)),
                           str(idx), "--min-ratio", "0.7"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    d = json.loads(proc.stdout)
    assert d["planned"] == 1


def test_cli_apply(tmp_path):
    idx = write_index(tmp_path, [
        {"path": "A.md", "broken_links": ["Beeta"]},
        {"path": "Beta.md", "broken_links": []},
    ])
    (tmp_path / "A.md").write_text("x [[Beeta]]", encoding="utf-8")
    (tmp_path / "Beta.md").write_text("ok", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(link_fixer.__file__)),
                           str(idx), "--root", str(tmp_path),
                           "--min-ratio", "0.7", "--apply"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    d = json.loads(proc.stdout)
    assert d["count"] == 1
    assert "[[Beta]]" in (tmp_path / "A.md").read_text(encoding="utf-8")


def test_cli_inexistente(tmp_path):
    proc = subprocess.run([sys.executable, str(Path(link_fixer.__file__)),
                           str(tmp_path / "nada.json")],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode != 0
