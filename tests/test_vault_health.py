import json
import subprocess
import sys
from pathlib import Path

import vault_health
from vault_health import grade, health


def idx(notes):
    return {"notes": notes, "summary": {}, "all_tags": {}}


def note(path, links=(), broken=0, tags=()):
    return {"path": path, "title": path, "tags": list(tags), "links": list(links),
            "broken_links": ["x"] * broken, "words": 10}


def test_grade():
    assert grade(95) == "A"
    assert grade(80) == "B"
    assert grade(70) == "C"
    assert grade(60) == "D"
    assert grade(59) == "F"


def test_vault_saudavel():
    g = health(idx([note("a.md", tags=["x"]), note("b.md", ["a"], tags=["x"])]))
    assert g["score"] == 100
    assert g["grade"] == "A"
    assert g["actions"] == ["Vault saudavel"]
    assert g["findings"]["broken_links"] == 0
    assert g["findings"]["orphans"] == 0
    assert g["findings"]["components"] == 1


def test_penalidade_links():
    g = health(idx([note("a.md", tags=["x"], broken=10)]))
    assert g["score"] == 79
    assert g["grade"] == "C"
    assert g["actions"][0] == "Corrigir 10 links quebrados"
    assert g["actions"][1] == "Conectar 1 notas orfas"


def test_orphans_e_componentes():
    g = health(idx([note("a.md", tags=["x"]), note("b.md", tags=["x"]),
                    note("c.md", tags=["x"]), note("d.md", tags=["x"]),
                    note("e.md", tags=["x"])]))
    assert g["score"] == 75
    assert g["grade"] == "C"
    assert "Conectar 5 notas orfas" in g["actions"]
    assert "Reduzir fragmentacao: 5 componentes" in g["actions"]


def test_tag_coverage():
    g = health(idx([note("a.md")]))
    assert g["score"] == 79
    assert g["grade"] == "C"
    assert "Melhorar cobertura de tags (0%)" in g["actions"]


def test_flagged():
    budget = {"summary": {"flagged": 3}}
    g = health(idx([note("a.md", tags=["x"])]), budget=budget)
    assert g["score"] == 96
    assert g["actions"] == ["Conectar 1 notas orfas", "Dividir 3 arquivos grandes"]


def test_budget_invalido():
    g = health(idx([note("a.md", tags=["x"])]), budget={"summary": {}})
    assert g["findings"]["flagged_files"] == 0
    assert g["score"] == 99
    assert g["actions"] == ["Conectar 1 notas orfas"]


def test_vault_vazio():
    g = health(idx([]))
    assert g["score"] == 100
    assert g["grade"] == "A"
    assert g["findings"] == {"notes": 0, "edges": 0, "broken_links": 0,
                             "orphans": 0, "hubs": 0, "components": 0,
                             "tag_coverage": 0.0, "flagged_files": 0}
    assert g["actions"] == ["Vault vazio"]


def test_raiz_inexistente(tmp_path):
    proc = subprocess.run([sys.executable, str(Path(vault_health.__file__)),
                           str(tmp_path / "nada.json")],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode != 0


def test_cli(tmp_path):
    p = tmp_path / "index.json"
    p.write_text(json.dumps(idx([note("a.md", tags=["x"])])), encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(vault_health.__file__)), str(p)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout) == {"score": 99, "grade": "A", "actions": 1}


def test_cli_com_budget_e_out(tmp_path):
    p = tmp_path / "index.json"
    p.write_text(json.dumps(idx([note("a.md")])), encoding="utf-8")
    b = tmp_path / "budget.json"
    b.write_text(json.dumps({"summary": {"flagged": 2}}), encoding="utf-8")
    out = tmp_path / "r.json"
    proc = subprocess.run([sys.executable, str(Path(vault_health.__file__)),
                           str(p), "--budget", str(b), "--out", str(out)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["findings"]["flagged_files"] == 2
    assert data["actions"] == ["Conectar 1 notas orfas",
                               "Melhorar cobertura de tags (0%)",
                               "Dividir 2 arquivos grandes"]
