Escreva APENAS o arquivo `vault_graph.py`. Primeira linha: `# vault_graph.py`.
Use apenas biblioteca padrão.

Implemente:

    def is_index_page(path) -> bool
    def detect_index_pages(index: dict, min_links: int = 20,
                           min_ratio: float = 0.25,
                           dense_min: int = 200) -> list[str]
    def build_graph(index: dict, exclude_index=False) -> dict
    def metrics(graph: dict) -> dict
    def mermaid(graph: dict, limit: int = 50) -> str

`index` e o JSON do `vault_index.py`: tem `notes`, cada um com `path` e
`links` (lista de alvos de wikilinks).

`is_index_page` recebe um caminho e retorna True se o nome do arquivo sem
extensao, em minusculas:
1. comeca com `readme`;
2. e igual a `indice`, `índice` ou `index`, ou comeca por um desses prefixos;
3. casa com `^(pagina|page)[-_ ]?\d+$` (paginas numeradas de livro).
Caso contrario, False.

`detect_index_pages` encontra indice pelo CONTEUDO com duas regras:

1. indice curto: `len(links) >= min_links` E
   `len(links) / max(words, 1) >= min_ratio`;
2. indice longo: `len(links) >= dense_min`, independente da densidade —
   um indice de livro com centenas de links e muitas palavras nao tem
   densidade alta, mas continua sendo um indice.

 Uma nota e considerada indice se satisfizer QUALQUER uma das regras.
Retorne os `path` ordenados. Notas sem `words` ou com `words` 0 sao ignoradas
pela regra 1, mas podem entrar pela regra 2.

`build_graph`:
1. `nodes` = todos os `path`, ordenados e sem duplicatas. O parametro
   `exclude_index` pode ser:
   - `False` (padrao): nada e removido;
   - `True`: remova notas cujo nome casa com `is_index_page`;
   - `"name"`: mesmo que True;
   - `"content"`: remova notas retornadas por `detect_index_pages`;
   - `"auto"`: remova a uniao de `"name"` e `"content"`.
   Notas removidas nao entram nos nodes nem nas arestas, como origem ou
   destino. Valor desconhecido levantar `ValueError`.
2. Para resolver um link: remova a ancora depois de `#`, pegue o ultimo
   componente depois de `/`, remova o sufixo `.md` (case-insensitive) e
   converta para minusculas.
3. Monte `stems`: `stem -> path`, usando o primeiro `path` em ordem ordenada
   quando houver colisao.
4. `edges` = pares `{"source": path_da_nota, "target": path_resolvido}` para
   cada link que resolve para um node existente e diferente da nota de origem.
   Sem duplicatas. Ordene por `(source, target)`.
5. Retorne `{"nodes": [...], "edges": [...]}`.
6. `index` sem `notes` retorna `{"nodes": [], "edges": []}`.

`metrics`:
1. `grau` = quantidade de vizinhos distintos (entrada + saida) por node.
2. `hubs` = nodes com grau >= 2, ordenados por `(-grau, path)`, limitados
   aos 5 primeiros. Cada item: `{"path": str, "degree": int}`.
3. `orphans` = nodes com grau 0, ordenados por `path`.
4. `components` = lista de listas de paths (componentes conexas do grafo
   nao direcionado), cada lista ordenada; a lista externa ordenada por
   `(-tamanho, primeiro_path)`.
5. Retorne:
   `{"hubs": [...], "orphans": [...], "components": [...],
    "summary": {"nodes": int, "edges": int, "hubs": int,
                "orphans": int, "components": int}}`

`mermaid`:
1. Comece com a linha `graph LR`.
2. Para cada edge (na ordem do grafo, ate `limit`), acrescente
   `  "origem" --> "destino"` com aspas duplas ao redor dos caminhos.
3. Substitua `"` por `'` dentro dos caminhos para nao quebrar o sintaxe.
4. Una com `\n` e termine com `\n`.
5. Grafo sem edges retorna apenas `graph LR\n`.

CLI:

    python vault_graph.py INDICE.json [--out ARQUIVO.json]
        [--mermaid ARQUIVO.mmd] [--top N]
        [--exclude-index [name|content|auto]]

- Le o JSON de indice como UTF-8. Arquivo inexistente: `FileNotFoundError`.
- `--out` escreve `{"graph": graph, "metrics": metrics}` com `indent=2`,
  `ensure_ascii=False`.
- `--mermaid` escreve o resultado de `mermaid(graph, limit=top)`.
- `--top` padrao 50.
- `--exclude-index` e opcional: sem valor, passa `"auto"`; com valor, passa
  a string escolhida ao `build_graph`. Ausente, passa `False`.
- stdout contem apenas `json.dumps(m["summary"], ensure_ascii=False)`.

Nao escreva explicacoes longas. Apenas o codigo.
