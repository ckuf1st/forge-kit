Escreva APENAS o arquivo `media_dedup.py`. Primeira linha: `# media_dedup.py`.

Implemente com biblioteca padrão:

    def sha256_file(path) -> str
    def plan(root) -> dict
    def apply_dry(plano: dict) -> dict
    def apply(plano: dict) -> dict

`plan` percorre `root` recursivamente e ignora componentes que começam com `.`
ou chamados `node_modules`. Agrupa arquivos por SHA-256. Só entram grupos com
2 ou mais arquivos. Dentro de cada grupo, `keep` é o caminho relativo
lexicograficamente menor; os demais são `duplicates`. Caminhos relativos com `/`.

Retorne:

    {"groups": [
       {"hash": str, "size": int, "keep": str,
        "duplicates": [str], "reclaimable": int}
     ],
     "summary": {"files": int, "duplicate_groups": int, "reclaimable": int}}

`size` é o tamanho em bytes de um arquivo do grupo. `reclaimable` do grupo é
`size * len(duplicates)`. `groups` ordenado por `reclaimable` decrescente e
depois por `hash`. `summary.reclaimable` é a soma. `root` inexistente:
`FileNotFoundError`.

`apply_dry` não apaga nada e retorna `{"would_delete": [str], "count": int}`
com todos os duplicatas, ordenados.

`apply` apaga os duplicatas e retorna `{"deleted": [str], "count": int}`.
Use `Path.unlink()`. Não apague o arquivo `keep`.

CLI:

    python media_dedup.py RAIZ [--apply] [--out ARQUIVO.json]

- Padrão: dry-run, stdout com `json.dumps(summary, ensure_ascii=False)`.
- `--apply` executa as exclusões e imprime `{"deleted": n}` (JSON).
- `--out` escreve o plano completo com `indent=2` e `ensure_ascii=False`.

Apenas o código.