Escreva APENAS o arquivo `daily_brief.py`. Primeira linha: `# daily_brief.py`.
Use apenas biblioteca padrão.

Implemente:

    def load_sources(paths: dict) -> dict
    def compose(sources: dict, budget: int = 1200) -> str

`load_sources` recebe um dict com chaves `daily`, `digest`, `triage`,
`budget`. Leia cada JSON como UTF-8. Chave ausente vira `{}`. Arquivo
inexistente levanta `FileNotFoundError`. Retorne um dict com as mesmas
chaves e os dados carregados.

`compose` monta um briefing com secoes:

1. `# Briefing YYYY-MM-DD` — data de `sources["daily"]["date"]` ou hoje.
2. `## Vault` — `- N nota(s) modificadas` e ate 3 linhas `- titulo (N palavras)`
   com os primeiros itens de `sources["daily"]["notes"]` ordenados por
   `words` decrescente.
3. `## Pipeline` — `- N execucoes, N aprovados, N reprovados` com
   `sources["digest"]["summary"]["runs"]`, `tests_passed`, `tests_failed`.
4. `## Erros` — ate 3 linhas `- Nx assinatura` com os grupos de
   `sources["triage"]["groups"]` ordenados por `count` decrescente. Se nao
   houver grupos, `- nenhum erro agrupado`.
5. `## Contexto` — `- N arquivo(s) acima do limite` com
   `sources["budget"]["summary"]["flagged"]`. Depois ate 3 linhas
   `- caminho (N tokens)` com os itens de `sources["budget"]["items"]`
   ordenados por `tokens` decrescente e filtrados por `flag is True`.

Formatacao: `\n` entre linhas, linha em branco antes de cada `##`,
substitua `\n` por espaço em titulos e assinaturas, valores ausentes viram 0
ou `""`. Trunque o resultado para no maximo `budget` chars, acrescentando
`...` se cortado (resultado final com no maximo `budget + 3`).

CLI:

    python daily_brief.py [--daily ARQUIVO] [--digest ARQUIVO]
        [--triage ARQUIVO] [--budget-json ARQUIVO] [--limit N] [--out ARQUIVO]

- `--limit` padrao 20 (limita notas e linhas por secao).
- `--out` escreve o briefing em UTF-8.
- stdout contem apenas o briefing uma vez.
- Arquivo inexistente: `FileNotFoundError`.

Apenas o código.
