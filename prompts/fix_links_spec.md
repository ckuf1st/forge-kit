Escreva APENAS o arquivo `fix_links.py`. Primeira linha: `# fix_links.py`.

Implemente com biblioteca padrão (`difflib.get_close_matches`):

    def suggest_fixes(index: dict, limit: int = 3) -> dict
    def apply_suggestions(index: dict, mapping: dict, root) -> dict

`index` é o JSON produzido por `vault_index.py`: tem `notes`, onde cada nota
tem `path` e `broken_links`.

`stems` = nomes (sem extensão) das notas, em minúsculas, únicos, ordenados.

Para cada nota e cada link quebrado, use
`get_close_matches(link.lower(), stems, n=limit, cutoff=0.6)`. Descarte quando
não houver candidato. Cada sugestão é:
`{"note": path_da_nota, "broken": link, "candidates": [...]}`

Retorne:

    {"suggestions": [...],
     "summary": {"notes": int, "broken": int, "with_suggestion": int}}

`notes` = quantidade de notas com pelo menos um link quebrado.
`broken` = total de links quebrados distintos considerados.
`with_suggestion` = quantidade de sugestões. Ordenar `suggestions` por
(`note`, `broken`). Manter a ordem dos candidatos devolvida pelo difflib.

`apply_suggestions` recebe `mapping` no formato
`{"caminho/da/nota.md": {"link_quebrado": "destino_escolhido"}}`. Para cada
nota do mapping que existir em `index` e cujo arquivo existir em `root`:

1. leia o arquivo como UTF-8;
2. substitua `[[quebrado]]` por `[[destino]]` e `[[quebrado|Alias]]` por
   `[[destino|Alias]]`, preservando o alias;
3. grave de volta somente se houve alteração.

Retorne `{"changed": [str], "count": int}` com os caminhos relativos alterados,
ordenados. Caminhos fora do índice são ignorados sem erro.

CLI:

    python fix_links.py INDICE.json [--limit N] [--out ARQUIVO.json]

- `--limit` padrão 3.
- Sem `--out`: stdout apenas `json.dumps(summary, ensure_ascii=False)`.
- Com `--out`: escreve as sugestões completas (`indent=2`, `ensure_ascii=False`)
  e imprime o resumo.
- arquivo de índice inexistente: `FileNotFoundError`.

Apenas o código.