import json
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import vault_daily
from vault_daily import brief, collect


def make_note(tmp, rel, text, date):
    p = tmp / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    ts = datetime.strptime(date, "%Y-%m-%d").timestamp()
    import os
    os.utime(p, (ts, ts))
    return p


def test_coleta_por_data(tmp_path):
    make_note(tmp_path, "a.md", "# Titulo A\ntexto #alpha\n", "2026-11-28")
    make_note(tmp_path, "b.md", "# Titulo B\noutro\n", "2026-11-27")
    r = collect(tmp_path, "2026-11-28")
    assert r["date"] == "2026-11-28"
    assert len(r["notes"]) == 1
    assert r["notes"][0]["title"] == "Titulo A"
    assert r["notes"][0]["tags"] == ["alpha"]
    assert r["summary"]["files"] == 1


def test_ignora_ocultos(tmp_path):
    make_note(tmp_path, ".obsidian/x.md", "x\n", "2026-11-28")
    make_note(tmp_path, "node_modules/y.md", "y\n", "2026-11-28")
    r = collect(tmp_path, "2026-11-28")
    assert r["notes"] == []


def test_frontmatter_e_hashtags(tmp_path):
    make_note(tmp_path, "a.md", "---\ntitle: Meu Titulo\n---\ncorpo #beta #Alpha\n",
              "2026-11-28")
    r = collect(tmp_path, "2026-11-28")
    assert r["notes"][0]["title"] == "Meu Titulo"
    assert r["notes"][0]["tags"] == ["alpha", "beta"]


def test_tags_do_frontmatter(tmp_path):
    make_note(tmp_path, "a.md", "---\ntags: [Alpha, beta]\n---\ncorpo #gamma\n",
              "2026-11-28")
    r = collect(tmp_path, "2026-11-28")
    assert r["notes"][0]["tags"] == ["alpha", "beta", "gamma"]
    assert r["summary"]["tags"] == 3


def test_hashtags_ignora_heading_e_code(tmp_path):
    text = "# Heading\ntexto #ok\n```\n#nao\n```\n"
    make_note(tmp_path, "a.md", text, "2026-11-28")
    assert collect(tmp_path, "2026-11-28")["notes"][0]["tags"] == ["ok"]


def test_ordem_e_limite(tmp_path):
    make_note(tmp_path, "pequena.md", "a b c\n", "2026-11-28")
    make_note(tmp_path, "grande.md", " ".join(["x"] * 50) + "\n", "2026-11-28")
    r = collect(tmp_path, "2026-11-28", limit=1)
    assert r["notes"][0]["path"] == "grande.md"
    assert r["summary"]["files"] == 2
    assert r["summary"]["words"] == 50


def test_data_invalida(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        collect(tmp_path, "28-11-2026")


def test_raiz_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        collect(tmp_path / "nada", "2026-11-28")


def test_raiz_e_arquivo(tmp_path):
    import pytest
    p = tmp_path / "a.md"
    p.write_text("x", encoding="utf-8")
    with pytest.raises(NotADirectoryError):
        collect(p, "2026-11-28")


def test_brief(tmp_path):
    make_note(tmp_path, "a.md", "# Nota\nalpha beta #tag\n", "2026-11-28")
    r = collect(tmp_path, "2026-11-28")
    out = brief(r)
    assert out.startswith("# Resumo 2026-11-28\n")
    assert "Arquivos: 1" in out
    assert "- **Nota**" in out
    assert "#tag" not in out.split("\n")[2] or "[tag]" in out


def test_brief_orcamento(tmp_path):
    make_note(tmp_path, "a.md", "x " * 1000 + "\n", "2026-11-28")
    out = brief(collect(tmp_path, "2026-11-28"), budget=100)
    assert len(out) <= 100
    assert out.endswith("...")


def test_cli(tmp_path):
    make_note(tmp_path, "a.md", "# Nota\nalpha\n", "2026-11-28")
    proc = subprocess.run([sys.executable, str(Path(vault_daily.__file__)),
                           str(tmp_path), "--date", "2026-11-28"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.startswith("# Resumo 2026-11-28")


def test_cli_com_out(tmp_path):
    make_note(tmp_path, "a.md", "# Nota\nalpha\n", "2026-11-28")
    dest = tmp_path / "r.json"
    proc = subprocess.run([sys.executable, str(Path(vault_daily.__file__)),
                           str(tmp_path), "--date", "2026-11-28",
                           "--out", str(dest)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(dest.read_text(encoding="utf-8"))["summary"]["files"] == 1
