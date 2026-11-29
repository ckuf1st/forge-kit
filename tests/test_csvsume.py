import json
import subprocess
import sys

import pytest

from csvsume import summary


def make(tmp_path, content):
    p = tmp_path / "dados.csv"
    p.write_text(content, encoding="utf-8")
    return p


def test_soma_basica(tmp_path):
    r = summary(make(tmp_path, "nome,valor,status\nA,10,ok\nB,5,ok\n"))
    assert r["total"] == 15.0
    assert r["linhas_validas"] == 2
    assert r["linhas_invalidas"] == 0
    assert r["erros"] == []


def test_ignora_status_diferente(tmp_path):
    r = summary(make(tmp_path, "nome,valor,status\nA,10,ok\nB,99,erro\n"))
    assert r["total"] == 10.0
    assert r["linhas_validas"] == 1
    assert r["linhas_invalidas"] == 1


def test_virgula_decimal(tmp_path):
    r = summary(make(tmp_path, 'nome,valor,status\nA,"1,5",ok\n'))
    assert r["total"] == 1.5
    assert r["linhas_validas"] == 1


def test_ponto_decimal_e_negativo(tmp_path):
    r = summary(make(tmp_path, "nome,valor,status\nA,2.5,ok\nB,-1,ok\n"))
    assert r["total"] == 1.5


def test_valor_invalido_nao_interrompe(tmp_path):
    r = summary(make(tmp_path, "nome,valor,status\nA,abc,ok\nB,2,ok\n"))
    assert r["total"] == 2.0
    assert r["linhas_invalidas"] == 1
    assert len(r["erros"]) == 1


def test_linha_com_colunas_faltando(tmp_path):
    r = summary(make(tmp_path, "nome,valor,status\nA,ok\nB,3,ok\n"))
    assert r["total"] == 3.0
    assert r["linhas_invalidas"] == 1


def test_status_com_espacos_e_maiusculas(tmp_path):
    r = summary(make(tmp_path, "nome,valor,status\nA,7, OK \n"))
    assert r["total"] == 7.0
    assert r["linhas_validas"] == 1


def test_arquivo_vazio(tmp_path):
    r = summary(make(tmp_path, ""))
    assert r == {"total": 0.0, "linhas_validas": 0, "linhas_invalidas": 0, "erros": []}


def test_sem_arquivo(tmp_path):
    with pytest.raises(FileNotFoundError):
        summary(tmp_path / "inexistente.csv")


def test_cli_json(tmp_path):
    p = make(tmp_path, "nome,valor,status\nA,3,ok\n")
    proc = subprocess.run(
        [sys.executable, "-c",
         "import csvsume,json,sys; print(json.dumps(csvsume.summary(sys.argv[1]), ensure_ascii=False))",
         str(p)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["total"] == 3.0
