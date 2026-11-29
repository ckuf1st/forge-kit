Escreva APENAS o arquivo `spec_check.py`. Primeira linha: `# spec_check.py`.

Implemente com biblioteca padrão:

    def check(text: str) -> dict

Avalie um texto de especificação com estas 7 regras, cada uma valendo 1 ponto:

1. contém `Escreva` ou `Implemente`;
2. contém `{` e `:` (define uma estrutura de retorno);
3. trata erro: contém `FileNotFoundError`, `ValueError`, `erro` ou `inválid`;
4. define CLI: contém `CLI` ou `python `;
5. restringe dependências: contém `biblioteca padrão` ou `stdlib`;
6. nomeia arquivo: contém `.py` ou `arquivo`;
7. tem pelo menos 200 caracteres.

Penalidade: para cada uma das palavras ambíguas `etc.`, `robusto`, `adequado`,
`melhor`, `simples` (caso insensível), subtraia 1 ponto. `score` nunca fica
abaixo de 0.

Retorne:

    {"score": int, "max": 7, "passed": bool, "issues": [str]}

`issues` é uma lista com uma mensagem legível para cada regra não atendida e
para cada palavra ambígua encontrada. `passed` é `score >= 5`.

CLI:

    python spec_check.py ARQUIVO [--min N]

- `--min` padrão 5.
- stdout: apenas `json.dumps(resultado, ensure_ascii=False)`.
- `sys.exit(0)` se `score >= min`; `sys.exit(1)` caso contrário.
- arquivo inexistente: `FileNotFoundError` (propague, sem traceback customizado).

Apenas o código.