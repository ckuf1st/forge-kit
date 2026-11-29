import json
import subprocess
import sys
from pathlib import Path

import outlier_report
from outlier_report import analyze, from_csv


def test_vazio():
    r = analyze([])
    assert r == {"count": 0, "mean": None, "median": None, "q1": None,
                 "q3": None, "iqr": None, "low": None, "high": None,
                 "outliers": []}


def test_um_valor():
    r = analyze([7.0])
    assert r["count"] == 1
    assert r["mean"] == 7.0
    assert r["median"] == 7.0
    assert r["outliers"] == []


def test_outlier_unico():
    r = analyze([1, 2, 3, 4, 5, 100])
    assert r["q1"] == 2.0
    assert r["q3"] == 5.0
    assert r["iqr"] == 3.0
    assert r["outliers"] == [100.0]


def test_sem_outlier():
    assert analyze([1, 2, 3, 4, 5])["outliers"] == []


def test_ordem_dos_outliers():
    r = analyze([100, 1, 2, 3, 4, 5, -50])
    assert r["outliers"] == [-50.0, 100.0]


def test_csv_basico(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("valor\n1\n2\n3\n4\n5\n100\n", encoding="utf-8")
    r = from_csv(p)
    assert r["count"] == 6
    assert r["outliers"] == [100.0]
    assert r["invalidos"] == 0


def test_csv_virgula_e_invalidos(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text('nome,valor\nA,"1,5"\nB,abc\nC,\nD,2\n', encoding="utf-8")
    r = from_csv(p, "valor")
    assert r["count"] == 2
    assert r["invalidos"] == 2


def test_coluna_customizada(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("x\n1\n2\n3\n", encoding="utf-8")
    assert from_csv(p, "x")["count"] == 3


def test_csv_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        from_csv(tmp_path / "nada.csv")


def test_cli(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("valor\n1\n2\n3\n4\n5\n100\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(outlier_report.__file__)), str(p)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    d = json.loads(proc.stdout)
    assert d == {"count": 6, "outliers": 1, "invalidos": 0}


def test_cli_com_out(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("valor\n1\n2\n3\n", encoding="utf-8")
    out = tmp_path / "r.json"
    proc = subprocess.run([sys.executable, str(Path(outlier_report.__file__)),
                           str(p), "valor", "--out", str(out)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(out.read_text(encoding="utf-8"))["count"] == 3
