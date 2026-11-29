# csvsume.py
import csv
import json
import sys


def _parse_valor(valor_bruto: str) -> float:
    texto = valor_bruto.strip()
    if not texto:
        raise ValueError("valor ausente")
    if "," in texto and "." in texto:
        raise ValueError(f"valor com separadores misturados: {valor_bruto!r}")
    texto = texto.replace(",", ".")
    return float(texto)


def summary(caminho) -> dict:
    resultado = {
        "total": 0.0,
        "linhas_validas": 0,
        "linhas_invalidas": 0,
        "erros": [],
    }

    with open(caminho, "r", encoding="utf-8", newline="") as arquivo:
        leitor = csv.reader(arquivo)
        try:
            cabecalho = next(leitor)
        except StopIteration:
            return resultado

        colunas_esperadas = ["nome", "valor", "status"]
        cabecalho_normalizado = [coluna.strip().lower() for coluna in cabecalho]
        if cabecalho_normalizado != colunas_esperadas:
            resultado["erros"].append(
                f"cabeçalho inválido: esperado {colunas_esperadas}, "
                f"obtido {cabecalho_normalizado}"
            )
            return resultado

        for numero_linha, linha in enumerate(leitor, start=2):
            if not linha or all(not campo.strip() for campo in linha):
                resultado["linhas_invalidas"] += 1
                resultado["erros"].append(
                    f"linha {numero_linha}: linha vazia"
                )
                continue

            if len(linha) < 3:
                resultado["linhas_invalidas"] += 1
                resultado["erros"].append(
                    f"linha {numero_linha}: colunas faltando"
                )
                continue

            nome, valor_bruto, status = linha[0], linha[1], linha[2]

            if not nome.strip():
                resultado["linhas_invalidas"] += 1
                resultado["erros"].append(
                    f"linha {numero_linha}: nome ausente"
                )
                continue

            if status.strip().lower() != "ok":
                resultado["linhas_invalidas"] += 1
                resultado["erros"].append(
                    f"linha {numero_linha}: status inválido: {status!r}"
                )
                continue

            try:
                valor = _parse_valor(valor_bruto)
            except ValueError as erro:
                resultado["linhas_invalidas"] += 1
                resultado["erros"].append(
                    f"linha {numero_linha}: {erro}"
                )
                continue

            resultado["linhas_validas"] += 1
            resultado["total"] += valor

    return resultado


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("uso: python csvsume.py <caminho.csv>", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(summary(sys.argv[1]), ensure_ascii=False))