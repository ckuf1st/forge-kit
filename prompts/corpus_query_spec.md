Escreva APENAS o arquivo `corpus_query.py`. Primeira linha: `# corpus_query.py`.

Ferramenta de recuperacao local: indexa arquivos grandes em trechos e devolve
somente os trechos relevantes dentro de um orcamento de tokens. Use apenas
biblioteca padrão.

Implemente:

    def chunk_lines(text: str, size: int = 200, overlap: int = 20) -> list[dict]
    def build_index(paths) -> dict
    def query(index: dict, terms: str, top: int = 3, budget: int = 1200) -> dict

`chunk_lines`:

1. `lines = text.splitlines()`. Texto vazio retorna `[]`.
2. Cada trecho tem no maximo `size` linhas. O proximo comeca `size - overlap`
   linhas depois do anterior (nunca com `overlap >= size`; nesse caso use
   `overlap = size - 1`).
3. Enquanto `start < len(lines)`, gere:
   `{"index": i, "start_line": start + 1,
     "end_line": min(start + size, len(lines)),
     "text": "\\n".join(lines[start:end]),
     "tokens": (len(texto_do_trecho) + 3) // 4}`
4. `start_line` e `end_line` sao 1-based e inclusivos.

`build_index`:

1. `paths` e uma lista de caminhos (str ou Path). Leia cada um como UTF-8
   com `errors="replace"`. Arquivo inexistente: `FileNotFoundError`.
2. Para cada arquivo, chame `chunk_lines` e acrescente `"path"` (como str)
   a cada trecho.
3. Retorne
   `{"chunks": [...], "summary": {"files": int, "chunks": int, "tokens": int}}`
   onde `tokens` e a soma dos tokens dos trechos.

`query`:

1. `words = terms.split()`; se vazio, retorne
   `{"results": [], "summary": {"matches": 0, "returned": 0, "tokens": 0}}`.
2. Para cada trecho, `score` = quantidade de palavras distintas de `words`
   que aparecem como substring no texto do trecho, case-insensitive.
   Descarte trechos com `score == 0`.
3. Ordene por `(-score, path, index)` e limite a `top`.
4. Monte `results` adicionando trechos enquanto a soma de `tokens` nao
   ultrapasse `budget`. O primeiro trecho sempre entra, mesmo que exceda.
5. Cada resultado:
   `{"path": str, "start_line": int, "end_line": int,
    "score": int, "tokens": int, "text": str}`
6. Retorne
   `{"results": [...], "summary": {"matches": int, "returned": int,
    "tokens": int}}`, onde `matches` e o total de trechos com score > 0
   antes do corte por `top` e `tokens` e a soma dos trechos devolvidos.

CLI com dois subcomandos:

    python corpus_query.py build ARQUIVO... --out INDICE.json
    python corpus_query.py query INDICE.json "termos" [--top N] [--budget N]

- `build`: escreve o indice com `indent=2`, `ensure_ascii=False` e imprime
  apenas o `summary` do indice como JSON.
- `query`: imprime o resultado completo como JSON (`ensure_ascii=False`),
  incluindo o texto dos trechos — esse e o unico caso em que texto aparece
  no stdout, e ele ja esta limitado por `budget`.
- `--top` padrao 3, `--budget` padrao 1200.
- arquivo de indice inexistente: `FileNotFoundError`.

Apenas o código.