import json
import subprocess
import sys
from pathlib import Path

import corpus_query
from corpus_query import build_index, chunk_lines, query


def test_chunk_basico():
    chunks = chunk_lines("a\nb\nc\nd\ne\n", size=2, overlap=1)
    assert len(chunks) == 5
    assert chunks[0] == {"index": 0, "start_line": 1, "end_line": 2,
                         "text": "a\nb", "tokens": 1}
    assert chunks[-1]["start_line"] == 5
    assert chunks[-1]["end_line"] == 5


def test_chunk_vazio():
    assert chunk_lines("") == []


def test_chunk_overlap_maior():
    chunks = chunk_lines("a\nb\nc\n", size=2, overlap=9)
    assert len(chunks) == 3


def test_chunk_uma_linha():
    chunks = chunk_lines("linha\n", size=200, overlap=20)
    assert chunks[0]["text"] == "linha"
    assert chunks[0]["tokens"] == 2


def test_build_index(tmp_path):
    (tmp_path / "a.md").write_text("alpha beta\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("alpha\n", encoding="utf-8")
    idx = build_index([tmp_path / "a.md", tmp_path / "b.md"])
    assert idx["summary"]["files"] == 2
    assert idx["summary"]["chunks"] == 2
    assert idx["chunks"][0]["path"] == str(tmp_path / "a.md")


def test_build_index_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        build_index([tmp_path / "nada.md"])


def test_query_score(tmp_path):
    (tmp_path / "a.md").write_text("alpha beta\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("alpha\n", encoding="utf-8")
    idx = build_index([tmp_path / "a.md", tmp_path / "b.md"])
    r = query(idx, "alpha beta", top=2, budget=10000)
    assert r["summary"]["matches"] == 2
    assert r["summary"]["returned"] == 2
    assert r["results"][0]["score"] == 2


def test_query_budget(tmp_path):
    (tmp_path / "a.md").write_text("alpha beta\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("alpha\n", encoding="utf-8")
    idx = build_index([tmp_path / "a.md", tmp_path / "b.md"])
    r = query(idx, "alpha", top=2, budget=1)
    assert r["summary"]["returned"] == 1
    assert r["results"][0]["tokens"] == 3


def test_query_sem_termos(tmp_path):
    p = tmp_path / "a.md"
    p.write_text("alpha\n", encoding="utf-8")
    assert query(build_index([p]), "") == {
        "results": [], "summary": {"matches": 0, "returned": 0, "tokens": 0}
    }


def test_query_sem_matches(tmp_path):
    (tmp_path / "a.md").write_text("alpha\n", encoding="utf-8")
    r = query(build_index([tmp_path / "a.md"]), "zzzz")
    assert r["summary"] == {"matches": 0, "returned": 0, "tokens": 0}


def test_query_top(tmp_path):
    (tmp_path / "a.md").write_text("alpha beta\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("alpha\n", encoding="utf-8")
    r = query(build_index([tmp_path / "a.md", tmp_path / "b.md"]), "alpha", top=1)
    assert r["summary"]["matches"] == 2
    assert r["summary"]["returned"] == 1


def test_cli_build_e_query(tmp_path):
    (tmp_path / "a.md").write_text("alpha beta\n", encoding="utf-8")
    idx_path = tmp_path / "idx.json"
    script = str(Path(corpus_query.__file__))
    b = subprocess.run([sys.executable, script, "build", str(tmp_path / "a.md"),
                        "--out", str(idx_path)],
                       capture_output=True, text=True, encoding="utf-8")
    assert b.returncode == 0, b.stderr
    assert json.loads(b.stdout)["files"] == 1
    q = subprocess.run([sys.executable, script, "query", str(idx_path), "beta"],
                       capture_output=True, text=True, encoding="utf-8")
    assert q.returncode == 0, q.stderr
    data = json.loads(q.stdout)
    assert data["summary"]["returned"] == 1
    assert "alpha beta" in data["results"][0]["text"]


def test_cli_build_com_size(tmp_path):
    p = tmp_path / "a.md"
    p.write_text("1\n2\n3\n4\n", encoding="utf-8")
    out = tmp_path / "i.json"
    proc = subprocess.run([sys.executable, str(Path(corpus_query.__file__)),
                           "build", str(p), "--out", str(out),
                           "--size", "2", "--overlap", "0"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["summary"]["chunks"] == 2


def test_cli_query_inexistente(tmp_path):
    proc = subprocess.run([sys.executable, str(Path(corpus_query.__file__)),
                           "query", str(tmp_path / "nada.json"), "x"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode != 0
