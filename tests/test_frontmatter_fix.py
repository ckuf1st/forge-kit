import json
import subprocess
import sys
from pathlib import Path

import frontmatter_fix
from frontmatter_fix import (
    fix_directory,
    fix_file,
    normalize_frontmatter,
    parse_frontmatter,
    render_frontmatter,
)


def test_parse_sem_frontmatter():
    fm, body = parse_frontmatter("ola\nmundo\n")
    assert fm == {}
    assert body == "ola\nmundo\n"


def test_parse_basico():
    text = "---\ntitle: Ola\ntags: [a, b]\n---\nCorpo\n"
    fm, body = parse_frontmatter(text)
    assert fm["title"] == "Ola"
    assert fm["tags"] == ["a", "b"]
    assert body == "Corpo\n"


def test_parse_lista_e_duplicada():
    text = "---\ntitle: A\ntitle: B\ntags:\n  - a\n  - b\n---\n"
    fm, _ = parse_frontmatter(text)
    assert fm["title"] == "B"
    assert fm["tags"] == ["a", "b"]


def test_parse_tags_string_virgula():
    text = "---\ntags: a, b, c\n---\n"
    fm, _ = parse_frontmatter(text)
    assert fm["tags"] == ["a", "b", "c"]


def test_normalize_frontmatter():
    fm = {
        "title": "  Ola  ",
        "tags": "a, b, a, , c",
        "empty": "",
        "none": None,
        "lst": [],
    }
    out = normalize_frontmatter(fm)
    assert list(out.keys()) == ["title", "tags"]
    assert out["title"] == "Ola"
    assert out["tags"] == ["a", "b", "c"]


def test_render_frontmatter_vazio():
    assert render_frontmatter({}) == ""


def test_render_frontmatter_lista():
    out = render_frontmatter({"title": "Ola", "tags": ["a", "b"]})
    assert out.startswith("---\n")
    assert "title: Ola\n" in out
    assert "tags:\n  - a\n  - b\n" in out
    assert out.rstrip().endswith("---")


def test_fix_file_dry_run(tmp_path):
    p = tmp_path / "n.md"
    p.write_text("---\ntitle:  Ola \ntags: a, a, b\nempty:\n---\nCorpo\n", encoding="utf-8")
    r = fix_file(p, apply=False)
    assert r["changed"] is True
    assert r["before_keys"] == ["title", "tags", "empty"]
    assert r["after_keys"] == ["title", "tags"]
    # dry-run não grava
    assert "empty:" in p.read_text(encoding="utf-8")


def test_fix_file_apply(tmp_path):
    p = tmp_path / "n.md"
    p.write_text("---\ntitle:  Ola \ntags: a, b\n---\nCorpo\n", encoding="utf-8")
    r = fix_file(p, apply=True)
    assert r["changed"] is True
    txt = p.read_text(encoding="utf-8")
    assert "title: Ola\n" in txt
    assert "tags:\n  - a\n  - b\n" in txt
    assert txt.endswith("Corpo\n")


def test_fix_file_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        fix_file(tmp_path / "x.md")


def test_fix_directory(tmp_path):
    (tmp_path / "a.md").write_text("---\ntags: a, a\n---\nA\n", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.md").write_text("---\ntitle: B\n---\nB\n", encoding="utf-8")
    r = fix_directory(tmp_path, apply=False)
    assert r["files"] == 2
    assert r["changed"] == 1
    assert len(r["items"]) == 2
    paths = [i["path"] for i in r["items"]]
    assert paths == sorted(paths)


def test_fix_directory_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        fix_directory(tmp_path / "nope")


def test_cli_file(tmp_path):
    p = tmp_path / "n.md"
    p.write_text("---\ntags: a, a\n---\nX\n", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(Path(frontmatter_fix.__file__)), str(p)],
        capture_output=True, text=True, encoding="utf-8"
    )
    assert proc.returncode == 0, proc.stderr
    d = json.loads(proc.stdout)
    assert d["changed"] is True


def test_cli_apply_out(tmp_path):
    p = tmp_path / "n.md"
    p.write_text("---\ntags: a, a\n---\nX\n", encoding="utf-8")
    out = tmp_path / "r.json"
    proc = subprocess.run(
        [sys.executable, str(Path(frontmatter_fix.__file__)), str(p), "--apply", "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8"
    )
    assert proc.returncode == 0, proc.stderr
    d = json.loads(proc.stdout)
    assert d["changed"] is True
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["changed"] is True
    assert "tags:\n  - a\n" in p.read_text(encoding="utf-8")


def test_cli_inexistente(tmp_path):
    proc = subprocess.run(
        [sys.executable, str(Path(frontmatter_fix.__file__)), str(tmp_path / "nada")],
        capture_output=True, text=True, encoding="utf-8"
    )
    assert proc.returncode != 0
