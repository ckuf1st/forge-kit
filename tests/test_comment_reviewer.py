import json
from pathlib import Path

import comment_reviewer


def test_scan_text_finds_todo_empty_and_commented_code():
    text = """
# TODO: refactor this
x = 1  # keep
# def old():
# print(x)
#
# just a note
"""
    got = comment_reviewer.scan_text(text, path="a.py")
    assert got == sorted(got, key=lambda d: (d["path"], d["line"], d["kind"], d["text"]))
    kinds = [(d["kind"], d["text"]) for d in got]
    assert ("todo", "TODO: refactor this") in kinds
    assert ("commented_code", "def old():") in kinds
    assert ("commented_code", "print(x)") in kinds
    assert ("empty", "") in kinds
    # normal inline comment not flagged as code/todo/empty
    assert all(d["text"] != "keep" for d in got)


def test_scan_text_ignores_fixme_as_todo_and_no_duplicates():
    text = "# FIXME: bug\n# FIXME: bug\n"
    got = comment_reviewer.scan_text(text, path="b.py")
    todos = [d for d in got if d["kind"] == "todo"]
    assert len(todos) == 1
    assert todos[0]["line"] == 1
    assert todos[0]["text"] == "FIXME: bug"


def test_scan_file_and_missing_file(tmp_path: Path):
    p = tmp_path / "x.py"
    p.write_text("# TODO: one\n# import os\n", encoding="utf-8")
    got = comment_reviewer.scan_file(str(p))
    assert {d["kind"] for d in got} == {"todo", "commented_code"}
    try:
        comment_reviewer.scan_file(str(tmp_path / "nope.py"))
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("expected FileNotFoundError")


def test_scan_paths_aggregates_and_ignores_missing(tmp_path: Path):
    a = tmp_path / "a.py"
    b = tmp_path / "b.py"
    a.write_text("# TODO: a\n#\n", encoding="utf-8")
    b.write_text("# HACK: b\n", encoding="utf-8")
    missing = tmp_path / "missing.py"
    res = comment_reviewer.scan_paths([str(a), str(missing), str(b)])
    assert res["files"] == 2
    assert res["summary"]["total"] == len(res["findings"])
    assert res["summary"]["todo"] == 2
    assert res["summary"]["empty"] == 1
    assert res["summary"]["commented_code"] == 0
    # ordered by (path,line,kind,text)
    assert res["findings"] == sorted(res["findings"], key=lambda d: (d["path"], d["line"], d["kind"], d["text"]))


def test_cli_outputs_summary_and_writes_out(tmp_path: Path, capsys):
    src = tmp_path / "c.py"
    src.write_text("# TODO: x\n", encoding="utf-8")
    out = tmp_path / "out.json"
    rc = comment_reviewer.main([str(src), "--out", str(out)])
    assert rc == 0
    captured = capsys.readouterr()
    summary = json.loads(captured.out.strip())
    assert summary == {"total": 1, "todo": 1, "empty": 0, "commented_code": 0}
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["summary"] == summary
    assert data["files"] == 1
