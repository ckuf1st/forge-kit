Escreva APENAS o arquivo `vault_index.py`. Use `# vault_index.py` como primeira linha do código.

Implemente:

    def index_vault(root) -> dict

`root` é um caminho para um diretório (pode ser str ou Path).

Retorne exatamente esta estrutura:

    {
      "notes": [
        {"path": "sub/nota.md", "title": "Titulo", "tags": ["a", "b"],
         "links": ["Outra"], "broken_links": ["Outra"], "words": 42}
      ],
      "summary": {"total_notes": int, "broken_links": int, "total_words": int},
      "all_tags": {"a": 2, "b": 1}
    }

Regras:

1. Encontre todos os arquivos `.md` recursivamente. Ignore qualquer caminho que
   tenha um componente começando com `.` (como `.obsidian`, `.git`) ou chamado
   `node_modules`.
2. `path`: caminho relativo a `root` usando `/` como separador. Ordene a lista
   `notes` por `path`.
3. Frontmatter: se o arquivo começar com `---`, leia as linhas `chave: valor`
   até o próximo `---`. O corpo é o que vem depois.
4. `title`: valor de `title:` no frontmatter; se ausente, o texto do primeiro
   cabeçalho `# Titulo` (sem o `#`); se ausente, o nome do arquivo sem extensão.
5. `tags`: reúna `tags:` do frontmatter (aceite `[a, b]` e também `a, b`) mais
   hashtags `#tag` no corpo. Hashtags só contam se a linha NÃO começar com `#`
   (cabeçalhos não são tags) e se a linha estiver fora de blocos de código
   delimitados por ``` (três crases). Minúsculas, sem duplicatas, ordenadas.
6. `links`: alvos de wikilinks `[[X]]` e `[[X|Alias]]` — use X, sem o alias.
   Sem duplicatas, ordenados, mantendo a caixa original.
7. `broken_links`: links cujo alvo não corresponde ao nome (stem, sem
   extensão) de nenhuma nota do vault. Compare sem diferenciar maiúsculas.
   Ordenados, sem duplicatas.
8. `words`: número de tokens separados por whitespace no corpo, sem o
   frontmatter. Inteiro.
9. `all_tags`: contagem de quantas notas usam cada tag. Ordenado por chave.
10. Vault vazio (sem .md): `notes` `[]`, `summary` com zeros, `all_tags` `{}`.
11. `root` inexistente: levantar `FileNotFoundError`. `root` existente mas
    não sendo diretório: levantar `NotADirectoryError`.
12. Use apenas biblioteca padrão. Nada de PyYAML.

Casos reais do Obsidian que DEVEM ser tratados:

13. Pipe escapado: em `[[Nota\|Alias]]`, a barra antes do `|` é só o escape do
    separador. O alvo é `Nota`, sem a barra final. Remova qualquer `\` no fim
    do alvo.
14. Caminho e âncora: em `[[Pasta/Nota#secao|Alias]]`, resolva usando apenas o
    último componente do caminho (`Nota`), ignorando a âncora (`#secao`). Em
    `links`, preserve o alvo original como aparece no texto (sem o alias).
15. Tags que não começam com letra (números, datas, IDs) são ignoradas, tanto
    no frontmatter quanto nas hashtags do corpo.

CLI:

    python vault_index.py RAIZ [--out ARQUIVO.json] [--exclude NOME]

- `--exclude` pode repetir; cada valor é um nome de componente a ignorar
  (além dos padrões do item 1).
- Sem `--out`: imprima no stdout apenas `json.dumps(summary, ensure_ascii=False)`.
- Com `--out`: escreva o índice completo no arquivo com `indent=2` e
  `ensure_ascii=False`, e imprima o resumo no stdout como acima.

Não escreva explicações longas. Apenas o código.
