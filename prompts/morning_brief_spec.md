Escreva APENAS o arquivo `morning_brief.py`. Primeira linha: `# morning_brief.py`.
Use apenas biblioteca padrão.

Implemente:

    def load_reports(paths: dict) -> dict
    def compose(reports: dict, limit: int = 1200) -> str

`load_reports` recebe um dict com chaves `daily`, `digest`, `triage`,
`budget`, cada valor sendo caminho para um JSON. Leia cada um como UTF-8.
Chave ausente vira `{}`. Arquivo inexistente levanta `FileNotFoundError`.
Retorne um dict com as mesmas chaves e os dados carregados.

`compose` monta um briefing em texto com estas secoes, nesta ordem:

1. `# Briefing YYYY-MM-DD` — data de `reports["daily"]["date"]` se existir,
   senao a data local de hoje.
2. `## Vault` — uma linha `- N nota(s) modificadas` com
   `len(daily.get("notes", []))`. Depois ate 3 linhas
   `- titulo (N palavras)` com os primeiros itens de `daily["notes"]`,
   ordenados por `words` decrescente.
3. `## Pipeline` — uma linha
   `- N execucoes, N testes aprovados, N reprovados` com
   `digest["summary"]["runs"]`, `tests_passed`, `tests_failed`. Se `summary`
   ausente, use zeros.
4. `## Erros` — ate 3 linhas `- Nx assinatura` com os primeiros grupos de
   `triage["groups"]`, ordenados por `count` decrescente. Se nao houver
   grupos, escreva `- nenhum erro agrupado`.
5. `## Contexto` — uma linha `- N arquivo(s) acima do limite` com
   `budget["summary"]["flagged"]`. Depois ate 3 linhas
   `- caminho (N tokens)` com os itens de `budget["items"]` ordenados por
   `tokens` decrescente e filtrados por `flag is True`.

Regras de formatacao:
- Use `\n` entre linhas e uma linha em branco antes de cada `##`.
- Titulos e assinaturas devem ter `\n` substituido por espaço.
-VALORES faltando ou tipos inesperados devem virar 0 ou `""`, sem excecao.
- Ao final, se o texto passar de `limit` caracteres, truncate em `limit`
  e acrescente `...` (o resultado final tera no maximo `limit + 3` chars).

CLI:

    python morning_brief.py --daily ARQUIVO.json --digest ARQUIVO.json
        --triage ARQUIVO.json --budget-json ARQUIVO.json
        [--limit N] [--out ARQUIVO.txt]

- `--limit` padrao 1200.
- `--out` escreve o briefing em UTF-8.
- stdout contem apenas o briefing (uma vez).
- Nenhum argumento de arquivo e obrigatorio: ausente vira `{}`.

Apenas o codigo.
