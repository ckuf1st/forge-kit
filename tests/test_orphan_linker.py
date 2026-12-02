import json
import subprocess
import sys
from pathlib import Path

import orphan_linker
from orphan_linker import apply_suggestions, find_orphans, load_index, suggest_links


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
        load_index(tmp_path / "nope.json")


def test_find_orphans():
    index = {"notes": [
        {"path": "A.md", "title": "A", "tags": [], "outgoing": []},
        {"path": "B.md", "title": "B", "tags": [], "outgoing": ["A"]},
        {"path": "C.md", "title": "C", "tags": [], "outgoing": []},
    ]}
    # A has incoming from B => not orphan; B has outgoing => not orphan; C isolated => orphan
    assert find_orphans(index) == ["C.md"]


def test_suggest_links_basic():
    index = {"notes": [
        {"path": "Orf.md", "title": "Python Data", "tags": ["python"], "outgoing": []},
        {"path": "A.md", "title": "Python Code", "tags": ["python", "code"], "outgoing": ["B.md"]},
        {"path": "B.md", "title": "Cooking", "tags": ["food"], "outgoing": ["A.md"]},
    ]}
    r = suggest_links(index, limit=3, min_score=0.1)
    assert r["summary"]["orphans"] == 1
    assert r["summary"]["suggested"] == 1
    assert r["summary"]["pairs"] == 1
    s = r["suggestions"][0]
    assert s["orphan"] == "Orf.md"
    assert s["candidates"][0]["path"] == "A.md"


def test_suggest_links_threshold_and_order():
    index = {"notes": [
        {"path": "O.md", "title": "Alpha Beta", "tags": ["t1"], "outgoing": []},
        {"path": "A.md", "title": "Alpha Beta Gamma", "tags": ["t1"], "outgoing": ["X"]},
        {"path": "B.md", "title": "Alpha", "tags": ["t1"], "outgoing": ["X"]},
        {"path": "X.md", "title": "X", "tags": [], "outgoing": ["A"]},
    ]}
    r = suggest_links(index, limit=3, min_score=0.0)
    cands = r["suggestions"][0]["candidates"]
    scores = [c["score"] for c in cands]
    assert scores == sorted(scores, reverse=True)
    # all above 0
    assert all(c["score"] >= 0.0 for c in cands)


def test_suggest_links_min_score_filters():
    index = {"notes": [
        {"path": "O.md", "title": "Python", "tags": ["python"], "outgoing": []},
        {"path": "A.md", "title": "Cooking", "tags": ["food"], "outgoing": ["B"]},
        {"path": "B.md", "title": "B", "tags": [], "outgoing": ["A"]},
    ]}
    r = suggest_links(index, limit=3, min_score=0.9)
    assert r["summary"]["suggested"] == 0
    assert r["summary"]["pairs"] == 0


def test_apply_suggestions(tmp_path):
    (tmp_path / "O.md").write_text("# O\nCorpo\n", encoding="utf-8")
    plan = {"suggestions": [{"orphan": "O.md", "candidates": [{"path": "A.md", "score": 0.5, "title": "A"}]}]}
    r = apply_suggestions(plan, tmp_path, backup_dir=tmp_path / "bk", dry_run=False)
    assert r["count"] == 1
    txt = (tmp_path / "O.md").read_text(encoding="utf-8")
    assert "## Links relacionados" in txt
    assert "- [[A]]" in txt
    assert (tmp_path / "bk" / "O.md").exists()


def test_apply_suggestions_dry_run_and_no_dup(tmp_path):
    (tmp_path / "O.md").write_text("# O\n\n## Links relacionados\n- [[A]]\n", encoding="utf-8")
    plan = {"suggestions": [{"orphan": "O.md", "candidates": [{"path": "A.md", "score": 0.5, "title": "A"}]}]}
    r = apply_suggestions(plan, tmp_path, dry_run=True)
    assert r["count"] == 0
    # no dup
    r2 = apply_suggestions(plan, tmp_path, dry_run=False)
    assert r2["count"] == 0


def test_cli(tmp_path):
    p = write_index(tmp_path, [
        {"path": "O.md", "title": "Python Data", "tags": ["python"], "outgoing": []},
        {"path": "A.md", "title": "Python Code", "tags": ["python"], "outgoing": ["X"]},
        {"path": "X.md", "title": "X", "tags": [], "outgoing": ["A"]},
    ])
    proc = subprocess.run([sys.executable, str(Path(orphan_linker.__file__)), str(p), "--min-score", "0.1"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    d = json.loads(proc.stdout)
    assert d["orphans"] == 1


def test_cli_apply(tmp_path):
    p = write_index(tmp_path, [
        {"path": "O.md", "title": "Python Data", "tags": ["python"], "outgoing": []},
        {"path": "A.md", "title": "Python Code", "tags": ["python"], "outgoing": ["X"]},
        {"path": "X.md", "title": "X", "tags": [], "outgoing": ["A"]},
    ])
    (tmp_path / "O.md").write_text("# O\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(orphan_linker.__file__)), str(p),
                           "--root", str(tmp_path), "--min-score", "0.1", "--apply"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    d = json.loads(proc.stdout)
    assert d["count"] == 1
    assert "[[A]]" in (tmp_path / "O.md").read_text(encoding="utf-8")


def test_cli_inexistente(tmp_path):
    proc = subprocess.run([sys.executable, str(Path(orphan_linker.__file__)), str(tmp_path / "nada.json")],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode != 0
