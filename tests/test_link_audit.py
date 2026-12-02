import json
import subprocess
import sys
from pathlib import Path

import link_audit
from link_audit import audit, load_index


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


def test_broken():
    r = audit({"notes": [{"path": "A.md", "outgoing": [], "broken_links": ["X", "Y"]}]})
    assert r["summary"]["broken"] == 2
    assert r["broken"] == [{"note": "A.md", "link": "X"}, {"note": "A.md", "link": "Y"}]


def test_self_link():
    r = audit({"notes": [{"path": "dir/A.md", "outgoing": ["A", "A#sec", "B"], "broken_links": []},
                         {"path": "B.md", "outgoing": [], "broken_links": []}]})
    assert r["self_link"] == [{"note": "dir/A.md", "link": "A"}, {"note": "dir/A.md", "link": "A#sec"}]
    assert r["summary"]["self_link"] == 2


def test_ambiguous():
    r = audit({"notes": [
        {"path": "a/Note.md", "outgoing": [], "broken_links": []},
        {"path": "b/Note.md", "outgoing": [], "broken_links": []},
        {"path": "C.md", "outgoing": ["Note"], "broken_links": []},
    ]})
    assert r["summary"]["ambiguous"] == 1
    assert r["ambiguous"][0]["note"] == "C.md"
    assert r["ambiguous"][0]["link"] == "Note"
    assert r["ambiguous"][0]["candidates"] == ["a/Note.md", "b/Note.md"]


def test_outside_vault():
    r = audit({"notes": [{"path": "A.md", "outgoing": ["https://x.com", "mailto:a@b", "/abs", "B"], "broken_links": []},
                         {"path": "B.md", "outgoing": [], "broken_links": []}]})
    links = [x["link"] for x in r["outside_vault"]]
    assert links == ["/abs", "https://x.com", "mailto:a@b"]
    assert r["summary"]["outside_vault"] == 3


def test_dedup_and_order():
    r = audit({"notes": [
        {"path": "B.md", "outgoing": ["B", "https://x"], "broken_links": ["Z", "Z"]},
        {"path": "A.md", "outgoing": ["A"], "broken_links": ["Y"]},
    ]})
    assert r["broken"] == [{"note": "A.md", "link": "Y"}, {"note": "B.md", "link": "Z"}]
    assert r["self_link"] == [{"note": "A.md", "link": "A"}, {"note": "B.md", "link": "B"}]
    assert r["outside_vault"] == [{"note": "B.md", "link": "https://x"}]


def test_summary_notes():
    r = audit({"notes": [{"path": "A.md"}, {"path": "B.md"}]})
    assert r["summary"]["notes"] == 2
    assert r["summary"]["broken"] == 0


def test_cli(tmp_path):
    p = write_index(tmp_path, [{"path": "A.md", "outgoing": ["A"], "broken_links": ["X"]}])
    proc = subprocess.run([sys.executable, str(Path(link_audit.__file__)), str(p)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    d = json.loads(proc.stdout)
    assert d["broken"] == 1
    assert d["self_link"] == 1


def test_cli_out(tmp_path):
    p = write_index(tmp_path, [{"path": "A.md", "outgoing": [], "broken_links": []}])
    out = tmp_path / "audit.json"
    proc = subprocess.run([sys.executable, str(Path(link_audit.__file__)), str(p), "--out", str(out)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert "summary" in saved
    assert saved["summary"]["notes"] == 1


def test_cli_inexistente(tmp_path):
    proc = subprocess.run([sys.executable, str(Path(link_audit.__file__)), str(tmp_path / "nada.json")],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode != 0
