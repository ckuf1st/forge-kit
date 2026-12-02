Escreva APENAS o arquivo `link_audit.py`. Primeira linha: `# link_audit.py`.
Use apenas biblioteca padrão.

Implemente:

    def load_index(path) -> dict
    def audit(index: dict) -> dict

`load_index`: lê JSON UTF-8. Arquivo inexistente levanta `FileNotFoundError`.

`audit` recebe o JSON de `vault_index.py` (`notes` com `path`, `outgoing`,
`broken_links`). Normalização de alvo: `split('#')[0]`, basename, remover `.md`
final, strip, lower.

Detecte:

- `broken`: para cada item em `broken_links` de cada nota -> `{"note": path, "link": link}`.
- `self_link`: para cada outgoing cujo alvo normalizado == stem da própria nota -> `{"note": path, "link": link}`.
- `ambiguous`: outgoing cujo alvo normalizado corresponde a mais de um stem de
  nota no índice -> `{"note": path, "link": link, "candidates": [path, ...]}` ordenados por path.
- `outside_vault`: outgoing que começa com `http://`, `https://`, `mailto:` ou `/`
  -> `{"note": path, "link": link}`.

Cada lista ordenada por `(note, link)` (e candidates ordenados). Não duplique
o mesmo `(note, link)` na mesma categoria.

Retorne:

    {"broken": [...], "self_link": [...], "ambiguous": [...], "outside_vault": [...],
     "summary": {"notes": int, "broken": int, "self_link": int, "ambiguous": int, "outside_vault": int}}

`notes` = total de notas no índice. Os counts são os tamanhos das listas.

CLI:

    python link_audit.py INDEX.json [--out FILE.json]

- stdout: apenas `json.dumps(resultado["summary"], ensure_ascii=False)`.
- `--out` escreve o resultado completo em JSON UTF-8 (`indent=2`).
- índice inexistente: `FileNotFoundError`.

Apenas o código.
