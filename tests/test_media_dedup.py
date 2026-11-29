import json
import subprocess
import sys
from pathlib import Path

import media_dedup
from media_dedup import apply, apply_dry, plan, sha256_file


def make(tmp, rel, data):
    p = tmp / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


def test_sha256():
    p = Path(__file__)
    assert len(sha256_file(p)) == 64


def test_grupo_simples(tmp_path):
    make(tmp_path, "a.jpg", b"mesmo")
    make(tmp_path, "b.jpg", b"mesmo")
    r = plan(tmp_path)
    assert r["summary"]["duplicate_groups"] == 1
    g = r["groups"][0]
    assert g["keep"] == "a.jpg"
    assert g["duplicates"] == ["b.jpg"]
    assert g["reclaimable"] == 5


def test_sem_duplicatas(tmp_path):
    make(tmp_path, "a.jpg", b"um")
    make(tmp_path, "b.jpg", b"dois")
    r = plan(tmp_path)
    assert r == {"groups": [], "summary": {"files": 2, "duplicate_groups": 0, "reclaimable": 0}}


def test_ignora_ocultos(tmp_path):
    make(tmp_path, "a.jpg", b"x")
    make(tmp_path, ".oculto/b.jpg", b"x")
    assert plan(tmp_path)["summary"]["files"] == 1


def test_ordem_dos_grupos(tmp_path):
    make(tmp_path, "a", b"1234")
    make(tmp_path, "b", b"1234")
    make(tmp_path, "c", b"12345678")
    make(tmp_path, "d", b"12345678")
    r = plan(tmp_path)
    assert r["groups"][0]["reclaimable"] == 8


def test_dry_nao_apaga(tmp_path):
    make(tmp_path, "a", b"x")
    make(tmp_path, "b", b"x")
    r = apply_dry(plan(tmp_path))
    assert r == {"would_delete": ["b"], "count": 1}
    assert (tmp_path / "b").exists()


def test_apply_apaga(tmp_path):
    make(tmp_path, "a", b"x")
    make(tmp_path, "b", b"x")
    r = apply(plan(tmp_path))
    assert r["count"] == 1
    assert (tmp_path / "a").exists()
    assert not (tmp_path / "b").exists()


def test_raiz_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        plan(tmp_path / "nada")


def test_cli_dry(tmp_path):
    make(tmp_path, "a", b"x")
    make(tmp_path, "b", b"x")
    proc = subprocess.run([sys.executable, str(Path(media_dedup.__file__)), str(tmp_path)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["duplicate_groups"] == 1
    assert (tmp_path / "b").exists()


def test_cli_apply(tmp_path):
    make(tmp_path, "a", b"x")
    make(tmp_path, "b", b"x")
    proc = subprocess.run([sys.executable, str(Path(media_dedup.__file__)),
                           str(tmp_path), "--apply"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["deleted"] == 1
    assert not (tmp_path / "b").exists()
