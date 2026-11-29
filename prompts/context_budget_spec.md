Escreva APENAS o arquivo `context_budget.py`. Primeira linha: `# context_budget.py`.

Implemente com biblioteca padrão:

    def estimate(text: str) -> int
    def analyze(path, limit: int = 2000) -> dict

`estimate` retorna `(len(text) + 3) // 4` (estimativa de tokens por caracteres).

`analyze` recebe um arquivo ou diretório:

1. Extensões aceitas: `.txt`, `.md`, `.py`, `.json`. Outras são ignoradas.
2. Em diretórios, percorra recursivamente e ignore componentes que começam com
   `.` ou que se chamam `node_modules`.
3. Para cada arquivo: `path` relativo (use `/`), `chars` (len do texto),
   `tokens` (estimate), `lines` (número de linhas), `flag` (True se tokens >
   limit).
4. Leia como UTF-8. Retorne:
   `{"items": [...], "summary": {"files": int, "tokens": int, "flagged": int}}`
5. `items` ordenado por `tokens` decrescente.
6. `path` inexistente: `FileNotFoundError`.

CLI:

    python context_budget.py CAMINHO [--limit N] [--out ARQUIVO.json]

- `--limit` padrão 2000.
- Sem `--out`: stdout contém apenas `json.dumps(summary, ensure_ascii=False)`.
- Com `--out`: escreve o resultado completo com `indent=2` e
  `ensure_ascii=False`, e imprime o resumo no stdout.

Apenas o código.