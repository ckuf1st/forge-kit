Escreva APENAS o arquivo `forge.py`. Primeira linha: `# forge.py`.

`forge.py` é a porta de entrada da pipeline: valida a spec antes de gastar
rodadas do Gemini, injeta requisitos de estilo e chama o `loop.py`.

Implemente com biblioteca padrão:

    STYLE_RULE
    def build_prompt(spec_text: str) -> str
    def preflight(spec_text: str, min_score: int = 5, checker=None) -> dict
    def run(spec_path, tests_path, out, logs, rounds: int = 3,
            loop=None, checker=None, dry_run: bool = False) -> dict

`STYLE_RULE` é exatamente:

    Requisitos de estilo obrigatórios:
    - O código deve passar em `ruff check` sem violações.
    - Imports ordenados, um por linha, sem imports ou variáveis não usados.
    - Use nomes descritivos; evite `data`, `temp`, `foo`, `result2`.

`build_prompt` retorna `spec_text` com duas quebras de linha, `STYLE_RULE` e
mais duas quebras no final. Se `spec_text` já contém `ruff check`
(caso insensível), retorne `spec_text` inalterado — a operação é idempotente.

`preflight`:
1. Se `checker` for None, tente carregar `spec_check.check` via
   `importlib.util.spec_from_file_location`. Tente primeiro o arquivo passado
   em `--spec-check` (quando houver), depois um `spec_check.py` ao lado deste
   arquivo e depois um `spec_check.py` no diretório pai. Se não encontrar,
   retorne `{"ok": True, "score": None, "issues": [], "skipped": True}`.
2. Com `checker` (uma função que recebe texto e devolve dict com `score` e
   `issues`), retorne
   `{"ok": bool(score >= min_score), "score": score,
     "issues": list(issues), "skipped": False}`.
3. Exceção ao carregar o módulo não deve quebrar o programa: trate como
   `skipped`.

`run`:
1. Leia `spec_path` como UTF-8. Arquivo inexistente: `FileNotFoundError`.
2. Chame `preflight`. Se `ok` for False, retorne
   `{"status": "rejected", "score": ..., "issues": [...],
     "reason": "spec abaixo do minimo"}` e NÃO chame o loop.
3. Se `dry_run` for True, retorne
   `{"status": "dry-run", "score": ..., "prompt_chars": int}`.
4. Crie `out` (mkdir -p) e escreva o prompt aumentado em
   `out/augmented_spec.md` (UTF-8).
5. Resolva `loop`: se None, procure `loop.py` ao lado deste arquivo e depois
   no diretório pai; se não achar, retorne
   `{"status": "error", "reason": "loop.py nao encontrado"}`.
6. Chame o loop via `subprocess.run([sys.executable, str(loop), "--spec",
   str(augmented), "--tests", str(tests_path), "--out", str(out), "--logs",
   str(logs), "--rounds", str(rounds)], capture_output=True, text=True,
   encoding="utf-8")`.
7. Retorne
   `{"status": "ok" if code == 0 else "failed", "exit": code,
     "score": score, "tail": "<ultimas 6 linhas de stdout+stderr>"}`.
   Nunca inclua o código gerado no retorno.

CLI:

    python forge.py SPEC --tests TESTS [--out OUT] [--logs LOGS]
        [--rounds N] [--min-score N] [--spec-check PATH] [--loop PATH] [--dry-run]

- `out` padrão `out`, `logs` padrão `logs`, `rounds` padrão 3.
- stdout: apenas `json.dumps(resultado, ensure_ascii=False)`.
- `sys.exit(0)` para `ok`/`dry-run`; `2` para `rejected`; `3` para `failed`/`error`.

Apenas o código.