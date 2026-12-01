import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import daily_brief
from daily_brief import compose, load_sources


def write(tmp, name, data):
    p = tmp / name
    p.write_text(json.dumps(data), encoding="utf-8")
    return str(p)


def daily():
    return {"date": "2026-12-01", "notes": [
        {"path": "a.md", "title": "Nota A", "words": 40, "tags": [], "preview": ""},
        {"path": "b.md", "title": "Nota B", "words": 20, "tags": [], "preview": ""},
        {"path": "c.md", "title": "Nota C", "words": 10, "tags": [], "preview": ""},
    ], "summary": {"files": 3, "words": 70, "tags": 0}}


def digest():
    return {"runs": [], "summary": {"runs": 4, "tests_passed": 90, "tests_failed": 2}}


def triage():
    return {"groups": [
        {"signature": "erro raro", "count": 1, "example": ""},
        {"signature": "erro comum", "count": 9, "example": ""},
        {"signature": "outro", "count": 3, "example": ""},
        {"signature": "quarto", "count": 2, "example": ""},
    ], "summary": {"lines": 20, "matched": 15, "groups": 4}}


def budget():
    return {"items": [
        {"path": "grande.md", "tokens": 9000, "flag": True},
        {"path": "medio.md", "tokens": 5000, "flag": True},
        {"path": "pequeno.md", "tokens": 100, "flag": False},
        {"path": "outro.md", "tokens": 3000, "flag": True},
    ], "summary": {"files": 4, "tokens": 14100, "flagged": 3}}


def test_load_sources(tmp_path):
    paths = {"daily": write(tmp_path, "d.json", daily()),
             "digest": write(tmp_path, "g.json", digest())}
    r = load_sources(paths)
    assert r["daily"]["date"] == "2026-12-01"
    assert r["digest"]["summary"]["runs"] == 4
    assert r["triage"] == {}
    assert r["budget"] == {}


def test_load_sources_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        load_sources({"daily": str(tmp_path / "nada.json")})


def test_compose_cabecalho():
    out = compose({"daily": daily()})
    assert out.startswith("# Briefing 2026-12-01")
    assert "## Vault" in out
    assert "3 nota(s) modificadas" in out


def test_compose_ordena_notas():
    out = compose({"daily": daily()})
    assert out.index("Nota A") < out.index("Nota B") < out.index("Nota C")


def test_compose_secoes():
    out = compose({"daily": daily(), "digest": digest(),
                   "triage": triage(), "budget": budget()})
    assert "4 execucoes, 90 testes aprovados, 2 reprovados" in out
    assert "9x erro comum" in out
    assert out.index("erro comum") < out.index("outro")
    assert "3 arquivo(s) acima do limite" in out
    assert "grande.md" in out
    assert "pequeno.md" not in out


def test_compose_sem_erros():
    out = compose({"triage": {"groups": []}})
    assert "nenhum erro agrupado" in out


def test_compose_vazio():
    out = compose({})
    assert out.startswith("# Briefing ")
    assert "0 nota(s) modificadas" in out
    assert "0 execucoes" in out


def test_compose_limite():
    out = compose({"daily": daily(), "triage": triage()}, limit=80)
    assert len(out) <= 83
    assert out.endswith("...")


def test_compose_quebra_linha_em_titulo():
    d = daily()
    d["notes"][0]["title"] = "Linha1\nLinha2"
    out = compose({"daily": d})
    assert "Linha1 Linha2" in out
    assert "Linha1\nLinha2" not in out


def test_cli(tmp_path):
    paths = {"daily": write(tmp_path, "d.json", daily()),
             "digest": write(tmp_path, "g.json", digest())}
    proc = subprocess.run([sys.executable, str(Path(daily_brief.__file__)),
                           "--daily", paths["daily"], "--digest", paths["digest"]],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.startswith("# Briefing 2026-12-01")


def test_cli_com_out(tmp_path):
    dest = tmp_path / "brief.txt"
    proc = subprocess.run([sys.executable, str(Path(daily_brief.__file__)),
                           "--out", str(dest)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert dest.read_text(encoding="utf-8").startswith("# Briefing ")
    assert proc.stdout.startswith("# Briefing ")
