import json
import subprocess
import sys
from pathlib import Path

import review_queue
from review_queue import build_queue, load_json


def write_json(tmp, name, data):
    p = tmp / name
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return p


def test_load_json(tmp_path):
    p = write_json(tmp_path, "a.json", {"x": 1})
    assert load_json(p) == {"x": 1}


def test_load_json_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        load_json(tmp_path / "nope.json")


def test_broken_links():
    index = {"notes": [
        {"path": "A.md", "tags": ["t"], "outgoing": [], "broken_links": ["X", "Y"]},
    ]}
    r = build_queue(index)
    assert r["summary"]["queued"] == 1
    item = r["items"][0]
    assert item["path"] == "A.md"
    # 2 broken * 20 + orphan (no in/out) 15 = 55
    assert item["score"] == 55
    assert any(x["type"] == "broken_links" and x["weight"] == 40 for x in item["reasons"])
    assert any(x["type"] == "orphan" and x["weight"] == 15 for x in item["reasons"])


def test_orphan():
    index = {"notes": [
        {"path": "A.md", "tags": ["t"], "outgoing": [], "broken_links": []},
        {"path": "B.md", "tags": ["t"], "outgoing": ["A"], "broken_links": []},
    ]}
    r = build_queue(index)
    # A has incoming from B, but no outgoing => not orphan; B has outgoing, not orphan
    # A: has incoming, so orphan? spec: "sem links de entrada e não tem outgoing"
    # A has no outgoing but HAS incoming from B => not orphan
    # B has outgoing => not orphan
    assert r["summary"]["queued"] == 0


def test_orphan_real():
    index = {"notes": [
        {"path": "A.md", "tags": ["t"], "outgoing": [], "broken_links": []},
        {"path": "B.md", "tags": ["t"], "outgoing": [], "broken_links": []},
    ]}
    r = build_queue(index)
    # both isolated: orphan +15
    assert r["summary"]["queued"] == 2
    for item in r["items"]:
        assert item["score"] == 15
        assert any(x["type"] == "orphan" for x in item["reasons"])


def test_missing_tags():
    index = {"notes": [
        {"path": "A.md", "tags": [], "outgoing": ["B"], "broken_links": []},
        {"path": "B.md", "tags": ["x"], "outgoing": ["A"], "broken_links": []},
    ]}
    r = build_queue(index)
    assert r["summary"]["queued"] == 1
    assert r["items"][0]["path"] == "A.md"
    assert any(x["type"] == "missing_tags" and x["weight"] == 10 for x in r["items"][0]["reasons"])


def test_large_file_from_budget():
    index = {"notes": [
        {"path": "A.md", "tags": ["t"], "outgoing": ["B"], "broken_links": []},
        {"path": "B.md", "tags": ["t"], "outgoing": ["A"], "broken_links": []},
    ]}
    budget = {"items": [{"path": "A.md", "tokens": 9000, "flag": True}]}
    r = build_queue(index, budget=budget)
    assert r["summary"]["queued"] == 1
    item = r["items"][0]
    assert item["path"] == "A.md"
    assert any(x["type"] == "large_file" and x["weight"] == 10 for x in item["reasons"])


def test_order_and_limit():
    index = {"notes": [
        {"path": "C.md", "tags": [], "outgoing": [], "broken_links": ["x"]},  # 20+15+10=45
        {"path": "A.md", "tags": [], "outgoing": [], "broken_links": []},      # 15+10=25
        {"path": "B.md", "tags": [], "outgoing": [], "broken_links": []},      # 25
    ]}
    r = build_queue(index, limit=2)
    assert r["summary"]["queued"] == 3
    assert r["summary"]["returned"] == 2
    assert [i["path"] for i in r["items"]] == ["C.md", "A.md"]


def test_by_type_counts_before_limit():
    index = {"notes": [
        {"path": "A.md", "tags": [], "outgoing": [], "broken_links": ["x"]},
        {"path": "B.md", "tags": [], "outgoing": [], "broken_links": ["y"]},
        {"path": "C.md", "tags": [], "outgoing": [], "broken_links": ["z"]},
    ]}
    r = build_queue(index, limit=1)
    assert r["summary"]["queued"] == 3
    assert r["summary"]["returned"] == 1
    assert r["summary"]["by_type"]["broken_links"] == 3
    assert r["summary"]["by_type"]["orphan"] == 3
    assert r["summary"]["by_type"]["missing_tags"] == 3


def test_cli(tmp_path):
    idx = write_json(tmp_path, "index.json", {"notes": [
        {"path": "A.md", "tags": [], "outgoing": [], "broken_links": ["x"]},
    ]})
    proc = subprocess.run(
        [sys.executable, str(Path(review_queue.__file__)), str(idx), "--limit", "10"],
        capture_output=True, text=True, encoding="utf-8"
    )
    assert proc.returncode == 0, proc.stderr
    d = json.loads(proc.stdout)
    assert d["queued"] == 1
    assert d["returned"] == 1


def test_cli_out_and_budget(tmp_path):
    idx = write_json(tmp_path, "index.json", {"notes": [
        {"path": "A.md", "tags": ["t"], "outgoing": ["B"], "broken_links": []},
        {"path": "B.md", "tags": ["t"], "outgoing": ["A"], "broken_links": []},
    ]})
    budget = write_json(tmp_path, "budget.json", {"items": [{"path": "A.md", "tokens": 5000, "flag": True}]})
    out = tmp_path / "q.json"
    proc = subprocess.run(
        [sys.executable, str(Path(review_queue.__file__)), str(idx),
         "--budget", str(budget), "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8"
    )
    assert proc.returncode == 0, proc.stderr
    summary = json.loads(proc.stdout)
    assert summary["queued"] == 1
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["items"][0]["path"] == "A.md"


def test_cli_inexistente(tmp_path):
    proc = subprocess.run(
        [sys.executable, str(Path(review_queue.__file__)), str(tmp_path / "nope.json")],
        capture_output=True, text=True, encoding="utf-8"
    )
    assert proc.returncode != 0
