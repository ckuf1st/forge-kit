import pytest

from calc import parse_number


def test_virgula():
    assert parse_number("1,5") == 1.5


def test_ponto():
    assert parse_number("1.5") == 1.5


def test_negativo_com_espaco():
    assert parse_number(" -2,25 ") == -2.25


def test_vazio_levanta():
    with pytest.raises(ValueError):
        parse_number("   ")


def test_nao_numerico_levanta():
    with pytest.raises(ValueError):
        parse_number("abc")
