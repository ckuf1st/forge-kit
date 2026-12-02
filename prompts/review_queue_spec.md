Escreva APENAS o arquivo `review_queue.py`. Primeira linha: `# review_queue.py`.
Use apenas biblioteca padrão.

Implemente:

    def load_json(path) -> dict
    def build_queue(index: dict, budget: dict | None = None, limit: int = 50) -> dict

`load_json`: lê JSON UTF-8. Arquivo inexistente levanta `FileNotFoundError`.

`build_queue` recebe o JSON de `vault_index.py` (`notes` com `path`, `tags`,
`outgoing`, `broken_links`) e opcionalmente o JSON de `context_budget.py`
(`items` com `path`, `tokens`, `flag`).

Para cada nota, calcule problemas e um score (soma dos pesos):

- `broken_links`: +20 por link quebrado (detalhe: quantidade). Peso total = 20*count.
- `orphan`: +15 se a nota não tem links de entrada e não tem `outgoing` (detalhe: "sem links de entrada/saida").
  Links de entrada são contados por alvo normalizado igual ao stem do caminho
  (basename sem `.md`, minúsculas), comparado com `outgoing` normalizados
  (split em `#`, pegar parte antes de `#`, basename, sem `.md`, minúsculas).
- `missing_tags`: +10 se `tags` estiver vazio ou ausente.
- `large_file`: +10 se o item correspondente no budget tiver `flag` True
  (detalhe: tokens). Se budget for None, não aplique.

Cada item da fila: `{"path": str, "score": int, "reasons": [{"type": str, "detail": str, "weight": int}]}`.
Inclua apenas notas com `score > 0`. Ordene por `score` desc, depois `path` asc.
Aplique `limit` (padrão 50) após ordenar.

Retorne:

    {"items": [...],
     "summary": {"notes": int, "queued": int, "returned": int,
                 "by_type": {"broken_links": int, "orphan": int,
                             "missing_tags": int, "large_file": int}}}

`notes` = total de notas no índice. `queued` = notas com score>0 antes do limit.
`returned` = len(items). `by_type` conta quantas notas na fila (antes do limit)
têm cada tipo.

CLI:

    python review_queue.py INDEX.json [--budget BUDGET.json] [--limit N] [--out FILE.json]

- `--limit` padrão 50.
- stdout: apenas `json.dumps(resultado["summary"], ensure_ascii=False)`.
- `--out` escreve o resultado completo em JSON UTF-8 (`indent=2`).
- arquivo inexistente: `FileNotFoundError`.

Apenas o código.
