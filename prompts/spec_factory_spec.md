Escreva APENAS o arquivo `spec_factory.py`. Primeira linha: `# spec_factory.py`.
Use apenas biblioteca padrão.

Implemente:

    def normalize_task(description: str) -> str
    def build_spec(description: str, name: str = "program") -> str
    def build_tests(description: str, name: str = "program") -> str
    def create_project(description: str, out_dir, name: str | None = None,
                       spec_checker=None) -> dict

`normalize_task`:
- remova espaços nas bordas e colapse múltiplos espaços em um só;
- se o resultado for vazio, levante `ValueError`.

`build_spec` use `normalize_task(description)` e retorne um texto de
especificação com:
- primeira linha `# spec.md`;
- menção ao arquivo `{name}.py`;
- menção ao comando `python {name}.py`;
- bloco de estrutura de retorno com `{` e `:`;
- tratamento de erro com `FileNotFoundError` ou `ValueError`;
- restrição a `biblioteca padrão`;
- pelo menos 200 caracteres.

`build_tests` use `normalize_task(description)` e retorne um esqueleto
`pytest` com `import pytest`, `from {name} import ...` e pelo menos um
`def test_...`.

`create_project`:
1. normalize a descrição;
2. se `name` for None, derive o slug da descrição (apenas `[a-z0-9_]`,
   no máximo 30 chars, default `"program"` se vazio);
3. crie `out_dir` (mkdir -p);
4. escreva `spec.md` e `test_{name}.py`;
5. se `spec_checker` for chamável, chame com o texto da spec e use
   `score` e `issues`;
6. se `spec_checker` for None, `score` é None e `issues` é `[]`;
7. `ready` é True quando `score is None or score >= 5`;
8. retorne
   `{"spec_path": str, "test_path": str, "score": int | None,
    "ready": bool, "issues": list[str]}`.

CLI:

    python spec_factory.py "DESCRICAO" [--name NOME] [--out-dir DIR]
        [--spec-check PATH]

- `--out-dir` padrão `out`.
- `--spec-check` carrega `check(text)` de um arquivo Python; ausente, usa
  `None`.
- stdout contem apenas `json.dumps(resultado, ensure_ascii=False)`.
- exit 0 se `ready`, 1 caso contrário.
- descrição vazia ou arquivo de spec-check inexistente: propague o erro.

Apenas o codigo.
