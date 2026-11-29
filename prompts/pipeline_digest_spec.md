Escreva APENAS o arquivo `pipeline_digest.py`. Primeira linha: `# pipeline_digest.py`.

Consolida os resultados das execucoes da pipeline em um relatorio compacto.
Implemente com biblioteca padrão:

    def scan_runs(root) -> list[dict]
    def digest(root) -> dict

`scan_runs`:

1. Liste os diretorios filhos de `root` cujo nome comeca com `out_`.
2. Para cada um, leia `meta.json` se existir. Campos usados: `files`
   (lista; use `len`), `chars`, `continues`, `elapsed_s`, `timestamp`.
   Valores ausentes viram 0 ou `""`.
3. Infira `provider` pelo nome do diretorio: contendo `chatgpt` -> "chatgpt",
   `deepseek` -> "deepseek", `qwen` -> "qwen", senao "gemini".
4. Procure o diretorio de logs correspondente trocando o prefixo `out_` por
   `logs_`. Nele:
   - `tests_passed` = soma de `(\d+) passed` em todos os `pytest_*.log`;
   - `tests_failed` = soma de `(\d+) failed` e `(\d+) error` nesses logs;
   - `err_files` = quantidade de `err_*.txt`;
   - `ruff_auto` = quantidade de linhas contendo `correcao` ou `correção`;
   - `ruff_issues` = quantidade de linhas contendo `ruff:` E `problema`.
5. Cada entrada:
   `{"name": str, "provider": str, "timestamp": str, "files": int,
    "chars": int, "continues": int, "elapsed_s": float,
    "tests_passed": int, "tests_failed": int, "err_files": int,
    "ruff_auto": int, "ruff_issues": int}`
6. Ordenar por `timestamp` crescente.

`digest` retorne:

    {"runs": scan_runs(root),
     "summary": {"runs": int, "tests_passed": int, "tests_failed": int}}

`root` inexistente: `FileNotFoundError`.

CLI:

    python pipeline_digest.py RAIZ [--out ARQUIVO.json]

- `--out` escreve o resultado completo com `indent=2`, `ensure_ascii=False`.
- stdout contem apenas `json.dumps(summary, ensure_ascii=False)`.

Apenas o código.
