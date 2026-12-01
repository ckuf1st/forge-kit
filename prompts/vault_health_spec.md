Escreva APENAS o arquivo `vault_health.py`. Primeira linha: `# vault_health.py`.
Use apenas biblioteca padrão.

Implemente:

    def health(index: dict, budget: dict | None = None) -> dict
    def grade(score: int) -> str

`health` recebe o JSON do `vault_index.py` e um relatorio opcional do
`context_budget.py`.

1. `nodes` = todos os `path`, ordenados e sem duplicatas.
2. Resolva links como em `vault_index`: remova ancora depois de `#`, pegue o
   ultimo componente depois de `/`, remova `.md`, compare sem maiusculas.
3. `edges` = pares unicos `(source, target)` para links que resolvem para um
   node existente e diferente da origem.
4. `grau` = vizinhos distintos (entrada + saida) por node.
5. `hubs` = nodes com grau >= 2, ordenados por `(-grau, path)`.
6. `orphans` = nodes com grau 0, ordenados por `path`.
7. `components` = quantidade de componentes conexas do grafo nao direcionado.
8. `broken_links` = soma de `len(note.get("broken_links", []))`.
9. `tag_coverage` = `notes_com_tags / total_notes`, com 0.0 se vazio.
10. `flagged_files` = `budget["summary"]["flagged"]` se `budget` tiver
    `summary.flagged`, senao 0.
11. Score (0 a 100):
    - comece em 100;
    - subtraia `min(20, broken_links * 2)`;
    - subtraia `min(10, orphans)`;
    - subtraia `min(20, max(0, components - 1) * 5)`;
    - se `tag_coverage < 0.5`, subtraia 20;
    - subtraia `min(10, flagged_files)`;
    - `score = max(0, score)`.
12. `grade(score)` retorna `A` (>=90), `B` (>=80), `C` (>=70),
    `D` (>=60) ou `F` (<60).
13. `actions` = lista de strings, uma por problema encontrado, ordenada por
    severidade:
    - se `broken_links > 0`: `Corrigir N links quebrados`;
    - se `orphans > 0`: `Conectar N notas orfas`;
    - se `components > 1`: `Reduzir fragmentacao: N componentes`;
    - se `tag_coverage < 0.5`: `Melhorar cobertura de tags (X%)`;
    - se `flagged_files > 0`: `Dividir N arquivos grandes`;
    - se nao houver problemas: `Vault saudavel`.
14. Retorne exatamente:

    {"score": int, "grade": str,
     "findings": {"notes": int, "edges": int, "broken_links": int,
                  "orphans": int, "hubs": int, "components": int,
                  "tag_coverage": float, "flagged_files": int},
     "actions": [str]}

15. `index` sem `notes` retorna score 100, grade A, findings com zeros e
    `actions: ["Vault vazio"]`.
16. `budget` invalido ou ausente nao levanta excecao.

CLI:

    python vault_health.py INDICE.json [--budget ARQUIVO.json] [--out ARQUIVO.json]

- `--budget` le o JSON do `context_budget.py`.
- `--out` escreve o resultado completo com `indent=2`, `ensure_ascii=False`.
- stdout contem apenas `{"score": N, "grade": str, "actions": N}`.
- arquivo de indice inexistente: `FileNotFoundError`.

Apenas o codigo.
