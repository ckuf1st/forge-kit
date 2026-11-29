Escreva APENAS o arquivo `knowledge_cli.py`. Primeira linha: `# knowledge_cli.py`.
Use apenas biblioteca padrão. Importe `kcli_core` e `kcli_format` do mesmo
diretorio (use `sys.path.insert(0, str(Path(__file__).resolve().parent))`).

Implemente:

    def build_parser() -> argparse.ArgumentParser
    def execute(args) -> dict
    def main(argv=None) -> int

`build_parser` cria um `ArgumentParser` com:

- `--tools-dir` (obrigatorio): diretorio com os scripts das ferramentas;
- `--path`: caminho de entrada (padrao `"."`);
- `--out-dir`: diretorio de saida (padrao `"out"`);
- `--timeout` (int, padrao 120);
- `--mode` (padrao `"summary"`, opcoes `json`, `text`, `summary`).

Subcomandos obrigatorios:

1. `list` — lista as ferramentas disponiveis;
2. `doctor` — executa todas as ferramentas em modo de simulacao;
3. um subcomando para cada nome em `kcli_core.tool_names()`.

Cada subcomando de ferramenta aceita `--path` proprio (opcional, sobrescreve o
global) e `--out` proprio (opcional).

`execute(args)`:

1. `list`: retorne
   `{"status": "ok", "tools": kcli_core.tool_names(), "rendered": ""}`.
2. `doctor`: para cada nome em `tool_names()`, monte `out = Path(args.out_dir) /
   "doctor" / f"{nome}.json"`, chame `kcli_core.run_tool` com o `path` do
   argumento e `tools_dir`; colete os resultados. Retorne
   `{"status": "ok" if todos ok else "failed", "results": resultados,
    "rendered": kcli_format.render(resultados, args.mode)}`.
3. subcomando de ferramenta: `out = Path(args.out)` se informado, senao
   `Path(args.out_dir) / f"{nome}.json"`. Chame `kcli_core.run_tool` e retorne
   `{"status": "ok" if ok else "failed", "results": [resultado],
    "rendered": kcli_format.render([resultado], args.mode)}`.

`main`:

1. `args = build_parser().parse_args(argv)`.
2. `result = execute(args)`.
3. escreva `result["rendered"]` no stdout (se vazio, nada).
4. `sys.exit(0)` se `status == "ok"`, senao `1`.
5. `tools_dir` inexistente: `FileNotFoundError`.

Nao escreva explicacoes longas. Apenas o codigo.
