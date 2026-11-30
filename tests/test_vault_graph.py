import json
import subprocess
import sys
from pathlib import Path

import vault_graph
from vault_graph import build_graph, mermaid, metrics


def idx(notes):
    return {"notes": notes, "summary": {}, "all_tags": {}}


def note(path, links=()):
    return {"path": path, "title": path, "tags": [], "links": list(links),
            "broken_links": [], "words": 1}


def test_grafo_basico():
    g = build_graph(idx([note("a.md", ["b"]), note("b.md", ["a"])]))
    assert g["nodes"] == ["a.md", "b.md"]
    assert g["edges"] == [
        {"source": "a.md", "target": "b.md"},
        {"source": "b.md", "target": "a.md"},
    ]


def test_resolve_ancora_e_caminho(tmp_path=False):
    g = build_graph(idx([note("a.md", ["Pasta/B#secao|Alias"]), note("b.md")]))
    assert g["edges"][0]["target"] == "b.md"


def test_ignora_link_broken():
    g = build_graph(idx([note("a.md", ["inexistente"])]))
    assert g["edges"] == []


def test_ignora_self_loop():
    g = build_graph(idx([note("a.md", ["A"])]))
    assert g["edges"] == []


def test_sem_duplicatas():
    g = build_graph(idx([note("a.md", ["b", "B", "Pasta/b"]), note("b.md")]))
    assert g["edges"] == [{"source": "a.md", "target": "b.md"}]


def test_grafo_vazio():
    assert build_graph(idx([])) == {"nodes": [], "edges": []}


def test_hubs_e_orphans():
    g = build_graph(idx([
        note("hub.md", ["a", "b", "c"]),
        note("a.md", ["hub"]), note("b.md", ["hub"]), note("c.md", ["hub"]),
        note("solto.md"),
    ]))
    m = metrics(g)
    assert m["hubs"][0]["path"] == "hub.md"
    assert m["hubs"][0]["degree"] == 3
    assert m["orphans"] == ["solto.md"]


def test_componentes():
    g = build_graph(idx([
        note("a.md", ["b"]), note("b.md", ["a"]),
        note("c.md", ["d"]), note("d.md", ["c"]),
        note("solto.md"),
    ]))
    m = metrics(g)
    assert len(m["components"]) == 3
    assert m["components"][0] == ["a.md", "b.md"]
    assert m["components"][-1] == ["solto.md"]


def test_summary():
    g = build_graph(idx([note("a.md", ["b"]), note("b.md")]))
    m = metrics(g)
    assert m["summary"] == {"nodes": 2, "edges": 1, "hubs": 0,
                            "orphans": 0, "components": 1}


def test_mermaid():
    g = build_graph(idx([note("a.md", ["b"]), note("b.md")]))
    assert mermaid(g) == 'graph LR\n  "a.md" --> "b.md"\n'


def test_mermaid_limite():
    g = build_graph(idx([note("a.md", ["b"]), note("b.md")]))
    assert mermaid(g, limit=0) == "graph LR\n"


def test_mermaid_aspas():
    g = {"nodes": ['a"1.md', "b.md"], "edges": [
        {"source": 'a"1.md', "target": "b.md"}]}
    assert "'" in mermaid(g)


def test_cli(tmp_path):
    p = tmp_path / "index.json"
    p.write_text(json.dumps(idx([note("a.md", ["b"]), note("b.md")])),
                 encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(vault_graph.__file__)), str(p)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["nodes"] == 2


def test_cli_com_mermaid(tmp_path):
    p = tmp_path / "index.json"
    p.write_text(json.dumps(idx([note("a.md", ["b"]), note("b.md")])),
                 encoding="utf-8")
    mmd = tmp_path / "g.mmd"
    proc = subprocess.run([sys.executable, str(Path(vault_graph.__file__)),
                           str(p), "--mermaid", str(mmd)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert mmd.read_text(encoding="utf-8").startswith("graph LR")


def test_cli_indice_inexistente(tmp_path):
    proc = subprocess.run([sys.executable, str(Path(vault_graph.__file__)),
                           str(tmp_path / "nao.json")],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode != 0
