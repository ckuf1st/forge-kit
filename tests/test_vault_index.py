import json
import subprocess
import sys
from pathlib import Path

import pytest

import vault_index
from vault_index import index_vault


def note(tmp, rel, text):
    p = tmp / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_nota_simples(tmp_path):
    note(tmp_path, "a.md", "uma duas tres\n")
    r = index_vault(tmp_path)
    assert r["summary"] == {"total_notes": 1, "broken_links": 0, "total_words": 3}
    assert r["notes"][0] == {
        "path": "a.md", "title": "a", "tags": [], "links": [],
        "broken_links": [], "words": 3,
    }


def test_ordem_deterministica(tmp_path):
    note(tmp_path, "z.md", "z\n")
    note(tmp_path, "a.md", "a\n")
    note(tmp_path, "sub/m.md", "m\n")
    r = index_vault(tmp_path)
    assert [n["path"] for n in r["notes"]] == ["a.md", "sub/m.md", "z.md"]


def test_frontmatter_titulo_e_tags(tmp_path):
    note(tmp_path, "a.md", "---\ntitle: Titulo\n tags: [alpha, Beta]\n---\ncorpo\n")
    n = index_vault(tmp_path)["notes"][0]
    assert n["title"] == "Titulo"
    assert n["tags"] == ["alpha", "beta"]
    assert n["words"] == 1


def test_tags_com_virgula(tmp_path):
    note(tmp_path, "a.md", "---\ntags: x, y\n---\ncorpo\n")
    assert index_vault(tmp_path)["notes"][0]["tags"] == ["x", "y"]


def test_hashtags_ignora_cabecalho_e_bloco_de_codigo(tmp_path):
    body = (
        "# Titulo\n"
        "texto #alpha #Beta\n"
        "```\n"
        "#gamma\n"
        "```\n"
    )
    note(tmp_path, "a.md", body)
    assert index_vault(tmp_path)["notes"][0]["tags"] == ["alpha", "beta"]


def test_wikilinks_com_alias(tmp_path):
    note(tmp_path, "a.md", "veja [[Outra]] e [[Terceira|Alias]]\n")
    n = index_vault(tmp_path)["notes"][0]
    assert n["links"] == ["Outra", "Terceira"]
    assert n["broken_links"] == ["Outra", "Terceira"]


def test_link_resolvido_por_stem(tmp_path):
    note(tmp_path, "a.md", "veja [[Outra]]\n")
    note(tmp_path, "outra.md", "destino\n")
    n = [n for n in index_vault(tmp_path)["notes"] if n["path"] == "a.md"][0]
    assert n["links"] == ["Outra"]
    assert n["broken_links"] == []


def test_link_case_insensitive(tmp_path):
    note(tmp_path, "a.md", "[[Destino]]\n")
    note(tmp_path, "destino.md", "ok\n")
    n = [n for n in index_vault(tmp_path)["notes"] if n["path"] == "a.md"][0]
    assert n["broken_links"] == []


def test_link_com_pipe_escapado(tmp_path):
    note(tmp_path, "a.md", "[[Destino\\|Alias]]\n")
    note(tmp_path, "destino.md", "ok\n")
    n = [n for n in index_vault(tmp_path)["notes"] if n["path"] == "a.md"][0]
    assert n["links"] == ["Destino"]
    assert n["broken_links"] == []


def test_link_com_caminho_e_ancora(tmp_path):
    note(tmp_path, "a.md", "[[Pasta/Destino#secao|Alias]]\n")
    note(tmp_path, "destino.md", "ok\n")
    n = [n for n in index_vault(tmp_path)["notes"] if n["path"] == "a.md"][0]
    assert n["links"] == ["Pasta/Destino#secao"]
    assert n["broken_links"] == []


def test_link_nao_atravessa_outro_wikilink(tmp_path):
    note(tmp_path, "a.md", "[[Primeiro[[Segundo]] e [[Ok]]\n")
    n = index_vault(tmp_path)["notes"][0]
    assert n["links"] == ["Ok", "Segundo"]


def test_hashtag_numerico_e_ignorado(tmp_path):
    note(tmp_path, "a.md", "# Titulo\nversao #2026, item #1 e tag #real\n")
    assert index_vault(tmp_path)["notes"][0]["tags"] == ["real"]


def test_tag_numerica_no_frontmatter_ignorada(tmp_path):
    note(tmp_path, "a.md", "---\ntags: [2026-10-02, valida]\n---\ncorpo\n")
    assert index_vault(tmp_path)["notes"][0]["tags"] == ["valida"]


def test_ignora_ocultos_e_node_modules(tmp_path):
    note(tmp_path, ".obsidian/x.md", "x\n")
    note(tmp_path, ".git/y.md", "y\n")
    note(tmp_path, "node_modules/z.md", "z\n")
    note(tmp_path, "ok.md", "ok\n")
    r = index_vault(tmp_path)
    assert r["summary"]["total_notes"] == 1
    assert r["notes"][0]["path"] == "ok.md"


def test_vault_vazio(tmp_path):
    r = index_vault(tmp_path)
    assert r == {
        "notes": [],
        "summary": {"total_notes": 0, "broken_links": 0, "total_words": 0},
        "all_tags": {},
    }


def test_raiz_inexistente(tmp_path):
    with pytest.raises(FileNotFoundError):
        index_vault(tmp_path / "nao_existe")


def test_raiz_e_arquivo(tmp_path):
    p = tmp_path / "arquivo.txt"
    p.write_text("x", encoding="utf-8")
    with pytest.raises(NotADirectoryError):
        index_vault(p)


def test_contagem_de_tags(tmp_path):
    note(tmp_path, "a.md", "---\ntags: [x, y]\n---\ncorpo\n")
    note(tmp_path, "b.md", "texto #x\n")
    note(tmp_path, "c.md", "texto #y\n")
    assert index_vault(tmp_path)["all_tags"] == {"x": 2, "y": 2}


def test_cli_resumo(tmp_path):
    note(tmp_path, "a.md", "uma duas\n")
    script = Path(vault_index.__file__)
    proc = subprocess.run(
        [sys.executable, str(script), str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["total_notes"] == 1


def test_cli_com_out(tmp_path):
    note(tmp_path, "a.md", "# Titulo\ncorpo\n")
    dest = tmp_path / "indice.json"
    script = Path(vault_index.__file__)
    proc = subprocess.run(
        [sys.executable, str(script), str(tmp_path), "--out", str(dest)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(dest.read_text(encoding="utf-8"))
    assert data["notes"][0]["title"] == "Titulo"
    assert json.loads(proc.stdout)["total_notes"] == 1


def test_cli_exclude_repetivel(tmp_path):
    note(tmp_path, "a.md", "a\n")
    note(tmp_path, "pular/b.md", "b\n")
    script = Path(vault_index.__file__)
    proc = subprocess.run(
        [sys.executable, str(script), str(tmp_path), "--exclude", "pular"],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["total_notes"] == 1
