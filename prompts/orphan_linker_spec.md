Escreva APENAS o arquivo `orphan_linker.py`. Primeira linha: `# orphan_linker.py`.
Use apenas biblioteca padrão.

Implemente:

    def load_index(path) -> dict
    def find_orphans(index: dict) -> list[str]
    def suggest_links(index: dict, limit: int = 3, min_score: float = 0.2) -> dict
    def apply_suggestions(plan: dict, root, backup_dir=None, dry_run: bool = False) -> dict

`load_index`: lê JSON UTF-8. Arquivo inexistente levanta `FileNotFoundError`.

`find_orphans`: retorne paths de notas que não têm links de entrada e não têm
`outgoing`. Entrada conta por alvo normalizado (split '#', basename, sem .md,
lower) igual ao stem da nota.

`suggest_links`:
- para cada órfã, sugira até `limit` notas não-órfãs com maior similaridade.
- similaridade = Jaccard sobre tokens de `title + tags` (lower, split em
  não-alfanuméricos, tokens com len>=2). Se união vazia, score 0.
- inclua apenas candidatos com `score >= min_score`.
- cada sugestão: `{"orphan": path, "candidates": [{"path": str, "score": float, "title": str}], ...}`
  candidates ordenados por `score` desc, depois `path` asc.
- retorne `{"suggestions": [...], "summary": {"orphans": int, "suggested": int, "pairs": int}}`
  ordenado por `orphan` asc. `suggested` = órfãs com pelo menos 1 candidato; `pairs` = total de candidatos.

`apply_suggestions`:
- `plan` tem `suggestions`. Para cada órfã com candidatos, insira no fim do
  arquivo (em `root`) uma seção `\n## Links relacionados\n` com `- [[stem]]`
  para cada candidato (stem = basename sem .md), apenas se a seção ainda não existir.
- se `dry_run`, não grave. Se gravar e `backup_dir` não for None, copie original
  para `backup_dir/<relpath>` antes.
- retorne `{"changed": [str], "count": int, "dry_run": bool, "backup_dir": str|None}`.

CLI:

    python orphan_linker.py INDEX.json [--root DIR] [--limit N] [--min-score F]
        [--apply] [--dry-run] [--backup-dir DIR] [--out FILE.json]

- sem `--apply`: stdout apenas `json.dumps(plan["summary"], ensure_ascii=False)`.
- com `--apply`: stdout apenas `json.dumps(resultado, ensure_ascii=False)`.
- `--out` escreve plano completo (`indent=2`).
- `--root` padrão: diretório pai do índice.

Apenas o código.
