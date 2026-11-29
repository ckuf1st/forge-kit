Escreva APENAS o arquivo `kcli_core.py`. Primeira linha: `# kcli_core.py`.
Use apenas biblioteca padrão.

`TOOLS` e um dicionario com exatamente estas 6 entradas (chave = nome do
comando). Cada valor tem `script`, `template`, `description`:

    budget    context_budget.py  ["{path}", "--out", "{out}"]        "Mede tokens por arquivo"
    index     vault_index.py     ["{path}", "--out", "{out}"]        "Indexa notas Markdown"
    dedup     media_dedup.py     ["{path}", "--out", "{out}"]        "Encontra duplicatas (dry-run)"
    digest    pipeline_digest.py ["{path}", "--out", "{out}"]        "Consolida execucoes da pipeline"
    outliers  outlier_report.py ["{path}", "valor", "--out", "{out}"] "Detecta outliers em CSV"
    slim      context_slim.py   ["{path}", "--out", "{out}"]        "Normaliza whitespace"

Implemente:

    def tool_names() -> list[str]
    def get_tool(name: str) -> dict
    def build_command(name, path, out, tools_dir, python=None) -> list[str]
    def run_tool(name, path, out, tools_dir, timeout=120, python=None) -> dict

`tool_names` retorna as chaves ordenadas.

`get_tool` retorna `TOOLS[name]`; nome desconhecido levanta `KeyError`.

`build_command`:
1. `python` ausente use `sys.executable`.
2. leia a entrada de `get_tool(name)`;
3. substitua `{path}` por `str(path)` e `{out}` por `str(out)` em cada
   elemento do `template`;
4. retorne `[str(python), str(Path(tools_dir) / entrada["script"]), *args]`.

`run_tool`:
1. `cmd = build_command(...)`.
2. execute com `subprocess.run(cmd, capture_output=True, text=True,
   encoding="utf-8", errors="replace", timeout=timeout)`.
3. meça `elapsed_s` com `round(time.time() - inicio, 2)`.
4. tente `json.loads(stdout)`; se falhar, use o ultimo trecho de 500 chars
   como texto simples (chave `data`).
5. `ok` e `returncode == 0`. `error` e `None` quando ok, senao o ultimo trecho
   de 300 chars de `stderr` (ou `"exit {codigo}"` se stderr vazio).
6. `TimeoutExpired` retorna
   `{"tool": name, "ok": False, "exit": 124, "data": None,
    "error": "timeout", "elapsed_s": elapsed, "command": cmd}`.
7. script inexistente (`FileNotFoundError` ao executar) retorna `exit` 127
   e `error` `"script ausente"`.
8. Retorno normal:
   `{"tool": name, "ok": bool, "exit": int, "data": ...,
    "error": str|None, "elapsed_s": float, "command": cmd}`.

Nao escreva explicacoes longas. Apenas o codigo.
