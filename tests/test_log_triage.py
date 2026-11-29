import json
import subprocess
import sys
from pathlib import Path

import log_triage
from log_triage import signature, triage, triage_file


def test_signature_remove_timestamp_numero_hex(tmp_path=False):
    a = signature("2026-11-26 10:30:01 ERROR falha 42 em 0x1A2B")
    b = signature("2026-11-27 11:00:59 ERROR falha 7 em 0xFFFF")
    assert a == b


def test_signature_remove_caminho():
    a = signature("ERROR ao abrir C:\\Users\\user\\a.txt")
    b = signature("error ao abrir /tmp/outro.txt")
    assert a == b


def test_agrupa_e_conta():
    text = (
        "INFO inicio\n"
        "2026-01-01 00:00:00 ERROR disco cheio em 42\n"
        "2026-01-01 00:00:01 ERROR disco cheio em 99\n"
        "WARNING outro problema\n"
    )
    r = triage(text)
    assert r["summary"] == {"lines": 4, "matched": 3, "groups": 2}
    assert r["groups"][0]["count"] == 2
    assert "disco cheio" in r["groups"][0]["signature"]


def test_example_e_primeira_linha():
    r = triage("ERROR x\nERROR x\n")
    assert r["groups"][0]["example"] == "ERROR x"


def test_top_limita():
    text = "ERROR a\nERROR b\nERROR c\n"
    r = triage(text, top=1)
    assert len(r["groups"]) == 1
    assert r["summary"]["groups"] == 3


def test_sem_correspondencia():
    r = triage("INFO ok\nDEBUG nada\n")
    assert r == {"groups": [], "summary": {"lines": 2, "matched": 0, "groups": 0}}


def test_ordem_por_contagem(tmp_path=False):
    r = triage("ERROR raro\nERROR comum\nERROR comum\n")
    assert r["groups"][0]["count"] == 2


def test_arquivo(tmp_path):
    p = tmp_path / "log.txt"
    p.write_text("ERROR arquivo\n", encoding="utf-8")
    assert triage_file(p)["summary"]["matched"] == 1


def test_arquivo_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        triage_file(tmp_path / "nada.log")


def test_cli(tmp_path):
    p = tmp_path / "log.txt"
    p.write_text("ERROR cli\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(log_triage.__file__)), str(p)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["matched"] == 1
