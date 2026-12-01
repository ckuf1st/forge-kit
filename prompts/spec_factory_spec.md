Escreva APENAS o arquivo `spec_factory.py`. Primeira linha: `# spec_factory.py`.
Use apenas biblioteca padrão.

Implemente:

    def normalize_task(description: str) -> str
    def slugify(description: str) -> str
    def build_spec(description: str, name: str = "program") -> str
    def build_tests(description: str, name: str = "program") -> str
    def preflight(spec_text: str, tests_text: str,
                  spec_checker=None, min_score: int = 5) -> dict
    def create_project(description: str, out_dir, name: str | None = None,
                       spec_checker=None, run_preflight: bool = False) -> dict

`normalize_task`: strip e colapse espacos. Vazio -> ValueError.

`slugify`: apenas [a-z0-9_], no maximo 30 chars, default "program" se vazio.

`build_spec` e `build_tests`: mesmas regras da versao anterior, com
estrutura do spec_check (score >= 5) e pelo menos 7 regras.

`preflight`:
1. se `spec_checker` for None, retorne
   `{"score": None, "ready": True, "issues": [], "tests": 0,
    "weak_tests": []}`.
2. chame `spec_checker(spec_text)` e use `score` e `issues`.
3. analise os testes com `ast`: conte funcoes `test_*`.
4. `weak_tests`: nomes de testes cujo tokens (palavras de 3+ letras, sem
   "test") nao aparecem no spec (minusculas).
5. `ready` = `score is None or (score >= min_score and not weak_tests)`.
6. retorne `{"score": int|None, "ready": bool, "issues": list[str],
    "tests": int, "weak_tests": list[str]}`.

`create_project`:
1. normalize e slugify.
2. crie `out_dir`.
3. escreva `spec.md` e `test_{name}.py`.
4. `preflight` eh executado apenas se `run_preflight=True` ou se
   `spec_checker` for fornecido.
5. retorne
   `{"spec_path": str, "test_path": str, "score": ..., "ready": bool,
    "issues": list[str], "preflight": dict}`.

CLI:

    python spec_factory.py "DESCRICAO" [--name NOME] [--out-dir DIR]
        [--spec-check PATH] [--preflight] [--min-score N]

- `--preflight` executa a checagem completa.
- Sem `--spec-check`, score None e ready True.
- `--spec-check` carrega `check(text)` de um arquivo.
- stdout contem apenas `json.dumps(resultado, ensure_ascii=False)`.
- exit 0 se `ready`, 1 caso contrario.
- descricao vazia ou arquivo inexistente: propague o erro.

Apenas o codigo.
