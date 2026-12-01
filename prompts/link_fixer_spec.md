Escreva APENAS o arquivo `link_fixer.py`. Primeira linha: `# link_fixer.py`.
Use apenas biblioteca padrão.

Implemente:

    def load_index(path) -> dict
    def plan_fixes(index: dict, min_ratio: float = 0.84) -> dict
    def apply_plan(plan: dict, root, backup_dir=None, dry_run: bool = False) -> dict

`load_index`: lê JSON UTF-8. Arquivo inexistente levanta `FileNotFoundError`.

`plan_fixes` recebe o JSON de `vault_index.py` (`notes` com `path` e
`broken_links`). Para cada link quebrado, escolha o melhor candidato entre os
stems das notas (nome sem extensão, minúsculas, únicos). Use
`difflib.SequenceMatcher(None, broken.lower(), stem).ratio()`.

Inclua apenas sugestões com `ratio >= min_ratio`. Cada item:
`{"note": path, "broken": link, "target": stem_escolhido, "ratio": float}`.
Ordene por `(note, broken)`. `summary`: `{"notes": int, "broken": int,
"planned": int, "skipped": int}` onde `notes` é quantidade de notas com pelo
menos um link quebrado, `broken` total de links quebrados distintos
considerados, `planned` itens incluídos, `skipped = broken - planned`.

`apply_plan` recebe `plan` com `items` (ou `suggestions`) e aplica em `root`.
Para cada nota existente em `root`:
1. leia UTF-8;
2. substitua `[[quebrado]]` por `[[destino]]` e `[[quebrado|Alias]]` por
   `[[destino|Alias]]`, preservando alias;
3. se mudou e não `dry_run`, copie o original para `backup_dir/<relpath>` antes
   de gravar (criando diretórios); se `backup_dir` for None, não faça backup;
4. grave apenas se mudou e não `dry_run`.

Retorne `{"changed": [str], "count": int, "dry_run": bool, "backup_dir": str|None}`
com caminhos relativos alterados, ordenados.

CLI:

    python link_fixer.py INDICE.json [--root DIR] [--min-ratio F]
        [--apply] [--dry-run] [--backup-dir DIR] [--out ARQUIVO.json]

- `--root` padrão é o diretório pai do índice.
- Sem `--apply`: stdout apenas `json.dumps(plan["summary"], ensure_ascii=False)`.
- Com `--apply`: aplica o plano e stdout apenas `json.dumps(resultado, ensure_ascii=False)`.
- `--out` escreve o plano completo (`indent=2`, ensure_ascii=False).
- índice inexistente: `FileNotFoundError`.

Apenas o código.
