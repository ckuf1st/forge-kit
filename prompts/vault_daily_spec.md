Escreva APENAS o arquivo `vault_daily.py`. Primeira linha: `# vault_daily.py`.
Use apenas biblioteca padrão.

Implemente:

    def collect(root, date: str | None = None, limit: int = 20) -> dict
    def brief(result: dict, budget: int = 800) -> str

`collect`:
1. `root` e um diretorio. Percorra recursivamente arquivos `.md`, ignorando
   componentes que comecam com `.` ou chamados `node_modules`.
2. `date` e uma string `AAAA-MM-DD`. Se None, use a data local de hoje.
3. Considere apenas arquivos cuja data local de modificacao (`time.localtime`
   sobre `st_mtime`) seja igual a `date`.
4. Para cada arquivo, leia ate 4000 chars em UTF-8 com `errors="replace"`.
   Extrair:
   - `title`: frontmatter `title:` se existir, senao o primeiro cabecalho
     `# Titulo`, senao o nome do arquivo sem extensao;
   - `tags`: reuna `tags:` do frontmatter (aceite `[a, b]` e `a, b`) com
     hashtags `#tag` no corpo. Minusculas, ordenadas, sem duplicatas.
     Ignore hashtags em linhas que comecam com `#` e em blocos ```;
   - `words`: quantidade de tokens separados por whitespace do corpo;
   - `preview`: primeiros 160 chars do corpo com whitespace normalizado.
5. Ordene por `words` decrescente e limite a `limit`.
6. Cada item: `{"path": str relativo com /, "title": str, "tags": [...],
   "words": int, "preview": str}`.
7. Retorne
   `{"date": str, "notes": [...], "summary": {"files": int,
    "words": int, "tags": int}}`, onde `files` e a quantidade de arquivos
   encontrados ANTES do limite, `words` e a soma das palavras dos itens
   retornados e `tags` e a quantidade de tags distintas nos itens retornados.
8. `root` inexistente: `FileNotFoundError`. `root` sendo arquivo:
   `NotADirectoryError`. `date` invalida (nao `AAAA-MM-DD`): `ValueError`.

`brief`:
1. Primeira linha: `# Resumo YYYY-MM-DD` com a data do resultado.
2. Segunda linha: `Arquivos: N | Palavras: N | Tags: N` com os numeros do
   summary.
3. Depois, uma linha por nota: `- **titulo** (palavras) [tag1, tag2] - preview`.
   Use os primeiros 8 itens.
4. Trunque o resultado para no maximo `budget` chars, acrescentando `...`
   se cortado.

CLI:

    python vault_daily.py RAIZ [--date AAAA-MM-DD] [--limit N]
        [--budget N] [--out ARQUIVO.json]

- `--limit` padrao 20, `--budget` padrao 800.
- `--out` escreve `collect` completo com `indent=2`, `ensure_ascii=False`.
- stdout contem apenas `brief(result, budget)`.

Nao escreva explicacoes longas. Apenas o codigo.
