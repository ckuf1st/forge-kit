import json
import subprocess
import sys
from pathlib import Path

import fix_links
from fix_links import apply_suggestions, suggest_fixes


def idx():
    return {
        "notes": [
            {"path": "a.md", "title": "a", "tags": [], "links": ["nota1", "zzzz"],
             "broken_links": ["nota1", "zzzz"], "words": 1},
            {"path": "nota2.md", "title": "nota2", "tags": [], "links": [],
             "broken_links": [], "words": 1},
        ],
        "summary": {"total_notes": 2, "broken_links": 2, "total_words": 2},
        "all_tags": {},
    }


def test_sugestao_proxima():
    r = suggest_fixes(idx())
    sug = r["suggestions"]
    assert len(sug) == 1
    assert sug[0]["note"] == "a.md"
    assert sug[0]["broken"] == "nota1"
    assert sug[0]["candidates"] == ["nota2"]


def test_sem_candidato_descartado():
    assert all(s["broken"] != "zzzz" for s in suggest_fixes(idx())["suggestions"])


def test_summary():
    assert suggest_fixes(idx())["summary"] == {"notes": 1, "broken": 2, "with_suggestion": 1}


def test_ordem():
    data = idx()
    data["notes"].append({"path": "0.md", "title": "0", "tags": [], "links": ["nota3"],
                          "broken_links": ["nota3"], "words": 1})
    data["notes"][0]["path"] = "z.md"
    r = suggest_fixes(data)
    assert [s["note"] for s in r["suggestions"]] == sorted(s["note"] for s in r["suggestions"])


def test_limite():
    data = idx()
    data["notes"][1]["path"] = "nota1.md"
    data["notes"].append({"path": "nota3.md", "title": "n", "tags": [], "links": [],
                          "broken_links": [], "words": 1})
    r = suggest_fixes(data, limit=1)
    assert len(r["suggestions"][0]["candidates"]) == 1


def test_apply_simples(tmp_path):
    (tmp_path / "a.md").write_text("veja [[nota1]]\n", encoding="utf-8")
    r = apply_suggestions(idx(), {"a.md": {"nota1": "nota2"}}, tmp_path)
    assert r == {"changed": ["a.md"], "count": 1}
    assert "[[nota2]]" in (tmp_path / "a.md").read_text(encoding="utf-8")


def test_apply_preserva_alias(tmp_path):
    (tmp_path / "a.md").write_text("veja [[nota1|Alias]]\n", encoding="utf-8")
    apply_suggestions(idx(), {"a.md": {"nota1": "nota2"}}, tmp_path)
    assert "[[nota2|Alias]]" in (tmp_path / "a.md").read_text(encoding="utf-8")


def test_apply_ignora_fora_do_indice(tmp_path):
    (tmp_path / "fora.md").write_text("[[nota1]]\n", encoding="utf-8")
    r = apply_suggestions(idx(), {"fora.md": {"nota1": "nota2"}}, tmp_path)
    assert r == {"changed": [], "count": 0}


def test_cli(tmp_path):
    p = tmp_path / "indice.json"
    p.write_text(json.dumps(idx()), encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(fix_links.__file__)), str(p)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["with_suggestion"] == 1
