Escreva APENAS o arquivo `frontmatter_fix.py`. Primeira linha: `# frontmatter_fix.py`.
Use apenas biblioteca padrão.

Implemente:

    def parse_frontmatter(text: str) -> tuple[dict, str]
    def normalize_frontmatter(fm: dict) -> dict
    def render_frontmatter(fm: dict) -> str
    def fix_file(path, apply: bool = False) -> dict
    def fix_directory(root, apply: bool = False) -> dict

`parse_frontmatter`:
- se o texto começar com `---\n` (ou `---\r\n`), extraia o bloco até a próxima
  linha `---`; retorne `(fm_dict, body)` onde `body` é o restante do texto.
- se não houver frontmatter válido, retorne `({}, text)`.
- suporte linhas `chave: valor`, `chave:` com itens `  - valor`, e
  `tags: [a, b]` ou `tags: a, b`.
- valores vazios viram `""`; aspas simples/duplas ao redor do valor são removidas.
- chave duplicada: a última ocorrência vence.

`normalize_frontmatter`:
- retorne um novo dict preservando a ordem das chaves;
- se existir `tags`, normalize para lista de strings, sem vazios, sem duplicatas
  (preservando ordem), aceitando string separada por vírgula ou lista;
- remova chaves cujo valor normalizado seja `""`, `[]`, `{}` ou `None`;
- strings são `strip()`adas.

`render_frontmatter`:
- se `fm` vazio, retorne `""`;
- caso contrário retorne frontmatter com delimitadores `---\n...\n---\n`;
- para listas, renderize como `chave:\n  - item`; para escalares, `chave: valor`.

`fix_file`:
1. leia o arquivo UTF-8; levante `FileNotFoundError` se ausente;
2. parse + normalize;
3. se diferente do original renderizado, `changed=True`; senão `False`;
4. se `apply` e `changed`, grave o arquivo com frontmatter normalizado + body;
5. retorne `{"path": str(path), "changed": bool, "before_keys": [str],
   "after_keys": [str]}`.

`fix_directory`:
- percorra recursivamente `*.md` em `root`; levante `FileNotFoundError` se root ausente;
- aplique `fix_file` em cada um (ordem por caminho);
- retorne `{"files": int, "changed": int, "items": [dict]}`.

CLI:

    python frontmatter_fix.py CAMINHO [--apply] [--out ARQUIVO.json]

- `CAMINHO` pode ser arquivo ou diretório.
- Sem `--apply`: dry-run (não grava).
- stdout: apenas `json.dumps(resumo, ensure_ascii=False)`.
- `--out` escreve o resultado completo em JSON UTF-8 (`indent=2`).
- caminho inexistente: `FileNotFoundError`.

Apenas o código.
