Escreva APENAS o arquivo `log_triage.py`. Primeira linha: `# log_triage.py`.

Implemente com biblioteca padrão:

    def signature(line: str) -> str
    def triage(text: str, top: int = 5) -> dict
    def triage_file(path, top: int = 5) -> dict

`signature` normaliza uma linha para agrupar erros repetidos:

1. remova timestamp `AAAA-MM-DD HH:MM:SS` com frações opcionais;
2. remova números isolados e literais hexadecimais `0x...`;
3. remova caminhos de arquivo (começando com `/` ou com letra de unidade
   seguida de `:` e `\`);
4. coloque em minúsculas, comprima espaços e remova espaços nas bordas.

`triage` considera apenas linhas que contêm, sem diferenciar maiúsculas, uma
destas palavras: `error`, `warn`, `warning`, `failed`, `exception`, `traceback`,
`critical`. Agrupa por `signature`, conta ocorrências e guarda a primeira linha
original (sem espaços nas bordas) como `example`.

Retorne:

    {"groups": [{"signature": str, "count": int, "example": str}],
     "summary": {"lines": int, "matched": int, "groups": int}}

`lines` é o total de linhas do texto. `groups` é o número de grupos distintos
antes do corte por `top`. A lista `groups` da saída é ordenada por `count`
decrescente e depois por `signature` crescente, e limitada a `top`.

`triage_file` lê o arquivo como UTF-8 com `errors="replace"` e chama `triage`.
`path` inexistente: `FileNotFoundError`.

CLI:

    python log_triage.py ARQUIVO [--top N] [--out ARQUIVO.json]

- `--top` padrão 5.
- Sem `--out`: stdout apenas `json.dumps(summary, ensure_ascii=False)`.
- Com `--out`: escreve o resultado completo (`indent=2`, `ensure_ascii=False`)
  e imprime o resumo.

Apenas o código.