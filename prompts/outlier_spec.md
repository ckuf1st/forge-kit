Escreva APENAS o arquivo `outlier_report.py`. Primeira linha: `# outlier_report.py`.

Implemente com biblioteca padrão:

    def analyze(values: list[float]) -> dict
    def from_csv(caminho, coluna: str = "valor") -> dict

`analyze`:

1. Lista vazia retorne
   `{"count": 0, "mean": None, "median": None, "q1": None, "q3": None,
    "iqr": None, "low": None, "high": None, "outliers": []}`.
2. Ordene os valores. `count` e o tamanho da lista original.
3. `mean = sum(values) / len(values)`; `median = statistics.median(values)`.
4. Quartis pelo metodo dos halves: se `n` e impar,
   `lower = ordenados[:n//2]` e `upper = ordenados[n//2+1:]`; se par,
   `lower = ordenados[:n//2]` e `upper = ordenados[n//2:]`.
   `q1 = statistics.median(lower)` se lower nao vazio, senao `ordenados[0]`.
   `q3 = statistics.median(upper)` se upper nao vazio, senao `ordenados[-1]`.
5. `iqr = q3 - q1`; `low = q1 - 1.5 * iqr`; `high = q3 + 1.5 * iqr`.
6. `outliers` = valores ordenados fora de `[low, high]`.
7. Arredonde `mean`, `median`, `q1`, `q3`, `iqr`, `low` e `high` com
   `round(x, 3)`.

`from_csv`:

1. Leia o CSV em UTF-8 com `csv.DictReader`.
2. Para cada linha, converta `linha[coluna]` com
   `float(str(valor).strip().replace(",", "."))`.
3. Valores invalidos ou ausentes sao ignorados e contados em `invalidos`.
4. Retorne o dict de `analyze` mais a chave `"invalidos": int`.
5. Arquivo inexistente: `FileNotFoundError`.

CLI:

    python outlier_report.py ARQUIVO [COLUNA] [--out ARQUIVO.json]

- `COLUNA` padrao `valor`.
- `--out` escreve o resultado completo com `indent=2`, `ensure_ascii=False`.
- stdout contem apenas
  `{"count": N, "outliers": M, "invalidos": K}` como JSON.

Apenas o código.
