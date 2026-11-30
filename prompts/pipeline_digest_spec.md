Escreva APENAS o arquivo `pipeline_digest.py`. Primeira linha: `# pipeline_digest.py`.
Use apenas biblioteca padrão.

Consolida os resultados das execucoes da pipeline em um relatorio compacto.
Implemente:

    def scan_runs(root) -> list[dict]
    def digest(root, latest=False, final=False) -> dict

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
   - `last_passed` / `last_failed`: mesmas contagens, mas lendo APENAS o
     `pytest_N.log` com maior N (ultima rodada daquele run). Se nao houver
     logs, ambos viram 0;
   - `err_files` = quantidade de `err_*.txt`;
   - `ruff_auto` = quantidade de linhas contendo `correcao` ou `correção`;
   - `ruff_issues` = quantidade de linhas contendo `ruff:` E `problema`.
5. Cada entrada:
    `{"name": str, "provider": str, "timestamp": str, "files": int,
     "chars": int, "continues": int, "elapsed_s": float,
     "tests_passed": int, "tests_failed": int, "err_files": int,
     "ruff_auto": int, "ruff_issues": int,
     "last_passed": int, "last_failed": int}`
6. Ordenar por `timestamp` crescente.

`digest` retorne:

    {"runs": ..., "summary": {"runs": int,
                              "tests_passed": int, "tests_failed": int}}

Por padrao use todos os runs de `scan_runs(root)`. Se `latest` for True, filtre:
para cada `name`, mantenha apenas a entrada com maior `timestamp` (em caso de
empate, a ultima na ordem de `scan_runs`). Se `final` for True, substitua
`tests_passed`/`tests_failed` de cada run por `last_passed`/`last_failed` antes
de montar o summary. `summary` e sempre calculado sobre os runs retornados.
Ordene o resultado por `timestamp` crescente.

`root` inexistente: `FileNotFoundError`.

CLI:

    python pipeline_digest.py RAIZ [--out ARQUIVO.json] [--latest] [--final]

- `--latest` usa `digest(root, latest=True)`.
- `--final` usa `digest(root, final=True)`.
- Combinaveis.
- `--out` escreve o resultado completo com `indent=2`, `ensure_ascii=False`.
- stdout contem apenas `json.dumps(summary, ensure_ascii=False)`.

Apenas o codigo.
