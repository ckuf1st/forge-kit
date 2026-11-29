# outlier_report.py
import argparse
import csv
import json
import math
import statistics
from pathlib import Path
from typing import Any


def analyze(values: list[float]) -> dict[str, Any]:
    """Calcula estatísticas descritivas e identifica outliers pelo método IQR."""
    if not values:
        return {
            "count": 0,
            "mean": None,
            "median": None,
            "q1": None,
            "q3": None,
            "iqr": None,
            "low": None,
            "high": None,
            "outliers": [],
        }

    ordenados = sorted(values)
    total_itens = len(ordenados)
    media = sum(ordenados) / total_itens
    mediana = statistics.median(ordenados)

    ponto_medio = total_itens // 2
    if total_itens % 2 == 1:
        metade_inferior = ordenados[:ponto_medio]
        metade_superior = ordenados[ponto_medio + 1 :]
    else:
        metade_inferior = ordenados[:ponto_medio]
        metade_superior = ordenados[ponto_medio:]

    quartil_1 = (
        statistics.median(metade_inferior)
        if metade_inferior
        else ordenados[0]
    )
    quartil_3 = (
        statistics.median(metade_superior)
        if metade_superior
        else ordenados[-1]
    )

    intervalo_iqr = quartil_3 - quartil_1
    limite_inferior = quartil_1 - 1.5 * intervalo_iqr
    limite_superior = quartil_3 + 1.5 * intervalo_iqr

    valores_outliers = [
        valor
        for valor in ordenados
        if valor < limite_inferior or valor > limite_superior
    ]

    return {
        "count": total_itens,
        "mean": round(media, 3),
        "median": round(mediana, 3),
        "q1": round(quartil_1, 3),
        "q3": round(quartil_3, 3),
        "iqr": round(intervalo_iqr, 3),
        "low": round(limite_inferior, 3),
        "high": round(limite_superior, 3),
        "outliers": valores_outliers,
    }


def from_csv(caminho: str | Path, coluna: str = "valor") -> dict[str, Any]:
    """Lê uma coluna numérica de um arquivo CSV e executa a análise de outliers."""
    caminho_arquivo = Path(caminho)
    if not caminho_arquivo.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {caminho_arquivo}")

    valores_validos: list[float] = []
    invalidos = 0

    with caminho_arquivo.open(mode="r", encoding="utf-8", newline="") as arquivo_csv:
        leitor = csv.DictReader(arquivo_csv)
        for linha in leitor:
            valor_bruto = linha.get(coluna)
            if valor_bruto is None:
                invalidos += 1
                continue

            texto_limpo = str(valor_bruto).strip().replace(",", ".")
            if not texto_limpo:
                invalidos += 1
                continue

            try:
                numero = float(texto_limpo)
            except ValueError:
                invalidos += 1
                continue

            if not math.isfinite(numero):
                invalidos += 1
                continue

            valores_validos.append(numero)

    relatorio = analyze(valores_validos)
    relatorio["invalidos"] = invalidos
    return relatorio


def main() -> None:
    """Ponto de entrada da linha de comando."""
    parser = argparse.ArgumentParser(
        description="Relatório estatístico e detecção de outliers em arquivos CSV."
    )
    parser.add_argument("arquivo", help="Caminho para o arquivo CSV de entrada")
    parser.add_argument(
        "coluna",
        nargs="?",
        default="valor",
        help="Nome da coluna a ser analisada (padrão: valor)",
    )
    parser.add_argument(
        "--out",
        dest="arquivo_saida",
        default=None,
        help="Caminho opcional para salvar o relatório JSON completo",
    )
    argumentos = parser.parse_args()

    relatorio_completo = from_csv(argumentos.arquivo, coluna=argumentos.coluna)

    if argumentos.arquivo_saida:
        caminho_saida = Path(argumentos.arquivo_saida)
        with caminho_saida.open(mode="w", encoding="utf-8") as arquivo_json:
            json.dump(relatorio_completo, arquivo_json, indent=2, ensure_ascii=False)

    resumo_stdout = {
        "count": relatorio_completo["count"],
        "outliers": len(relatorio_completo["outliers"]),
        "invalidos": relatorio_completo["invalidos"],
    }
    print(json.dumps(resumo_stdout, ensure_ascii=False))


if __name__ == "__main__":
    main()
