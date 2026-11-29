Escreva APENAS o arquivo `context_slim.py`. Primeira linha: `# context_slim.py`.

Ferramenta de reducao de tokens **segura e verificavel**: so normaliza
whitespace; nunca reescreve conteudo. Use apenas biblioteca padrão.

Implemente:

    def slim(text: str) -> str
    def verify(original: str, result: str) -> dict
    def analyze(original: str, result: str) -> dict
    def slim_file(path, dry_run: bool = True) -> dict

`slim`:

1. Processe linha a linha. Uma linha cujo `lstrip()` comeca com ``` alterna
   o estado de "dentro de bloco de codigo" (a linha da cerca tambem alterna).
2. Dentro de um bloco de codigo, mantena a linha **exatamente como esta**.
3. Fora de blocos, aplique `rstrip()` (remove espacos e tabs no fim).
4. Collapse sequencias de linhas vazias em no maximo UMA linha vazia.
5. Remova linhas vazias no final e garanta exatamente uma quebra de linha
   final se o resultado nao estiver vazio. Texto vazio retorna `""`.
6. Nao altere ordem de linhas, palavras, headings, links nem frontmatter.

`verify` retorne exatamente:

    {"ok": bool, "headings": bool, "links": bool,
     "code_blocks": bool, "words": bool}

- `headings`: lista de linhas que comecam com `#` fora de blocos de codigo,
  depois de `rstrip()`, identica nos dois textos.
- `links`: todos os `[[...]]` encontrados por regex, na mesma ordem, identicos.
- `code_blocks`: concatenacao exata das linhas dentro de cerca de codigo.
- `words`: `original.split() == result.split()`.
- `ok`: todos os quatro True.

`analyze` retorne:

    {"chars_before": int, "chars_after": int,
     "tokens_before": int, "tokens_after": int,
     "saved_tokens": int, "saved_pct": float}

`tokens = (len(texto) + 3) // 4`. `saved_pct` arredondado a 1 casa.

`slim_file` le UTF-8, chama `slim`, `verify` e `analyze`. Se `dry_run` for
False e o texto mudou, grave de volta. Retorne o dict de `analyze` mais
`{"path": str, "changed": bool, "ok": bool}`.

CLI:

    python context_slim.py CAMINHO [--apply] [--out ARQUIVO.json] [--limit N]

- CAMINHO pode ser arquivo ou diretorio. Em diretorios, percorra
  recursivamente, aceite só `.md` e `.txt`, ignore componentes que comecam
  com `.` ou chamados `node_modules`.
- Ordene os arquivos por caminho e processe no maximo `N` (padrao: todos).
- Padrao e dry-run; `--apply` grava.
- `--out` escreve o relatorio completo com `indent=2`, `ensure_ascii=False`.
- stdout contem apenas:
  `{"files": int, "tokens_before": int, "tokens_after": int,
    "saved_tokens": int, "saved_pct": float, "changed": int, "unsafe": int}`
  onde `unsafe` e a quantidade de arquivos cujo `verify.ok` e False.
- arquivo inexistente: `FileNotFoundError`.

Apenas o código.