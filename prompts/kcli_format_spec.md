Escreva APENAS o arquivo `kcli_format.py`. Primeira linha: `# kcli_format.py`.
Use apenas biblioteca padrão.

    def preview(data, limit: int = 200) -> str
    def render(results: list[dict], mode: str = "json") -> str
    def summary(results: list[dict]) -> dict

`preview`: `json.dumps(data, ensure_ascii=False)` truncado em `limit` chars
com `"..."` no final se passar do limite. `data=None` vira `"null"`.

`render`:
1. `mode == "json"`: `json.dumps(results, ensure_ascii=False)`.
2. `mode == "text"`: uma linha por resultado, no formato
   `NOME: OK|FAIL exit=N erro=...` onde `erro` e `r.get("error")` ou `""`.
   Linhas vazias sao removidas; texto final sem quebra extra.
3. `mode == "summary"`: `json.dumps(summary(results), ensure_ascii=False)`.
4. Outro modo: levantar `ValueError`.

`summary` retorna exatamente:

    {"ok": int, "failed": int,
     "tools": [str, ...],
     "elapsed_s": float}

`ok` = quantidade de `r.get("ok") is True`. `failed` = tamanho da lista - ok.
`tools` = nomes em `r.get("tool", "")`, ordenados, sem duplicatas e sem vazios.
`elapsed_s` = `round(soma de r.get("elapsed_s", 0), 2)`.

Resultados com `tool` ausente devem ser ignorados em `tools`, mas contados em
`ok`/`failed`.

Apenas o codigo.
