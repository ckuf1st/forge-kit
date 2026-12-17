# Contribuindo

Obrigado por querer melhorar o forge-kit. Antes de abrir um PR, rode a validação:

```powershell
python -m pytest tests -q
python -m ruff check --select E4,E7,E9,F,I,UP pipeline tools setup.py
python -m compileall -q pipeline tools scripts
```

O GitHub Actions executa exatamente esses três passos em cada push e PR.

## Como o projeto é organizado

- `pipeline/` — `bridge_base.py` (lógica comum das 10 pontes) + um
  `*_bridge.py` fino por provider (só o `ProviderSpec`) e o orquestrador.
  Corrigiu bug de ponte? Corrija na base, uma vez. Seletor novo entra no
  spec + fixture em `examples/fixtures/` + teste offline; seletor não
  validado no site real é marcado experimental, nunca "validado".
- `prompts/` + `tests/` — o contrato. **Escreva o teste antes da spec** quando
  for criar um programa novo; isso evita specs que contradizem os testes.
- `tools/` — programas gerados e validados. Prefira gerar pela pipeline do que
  escrever direto, para manter o histórico em `out_*`.
- `skill/` — versão portátil do fluxo para OpenCode/Claude.

## Adicionando um programa novo

1. Crie `prompts/nome_spec.md` seguindo as sete regras do `spec_check`.
2. Crie `tests/test_nome.py` cobrindo cada regra da spec.
3. Rode o preflight: `python pipeline/forge.py prompts/nome_spec.md --tests tests/test_nome.py --dry-run`.
4. Rode o ciclo com `--out out_nome --logs logs_nome`.
5. Copie o resultado para `tools/`, adicione ao README e rode a validação.

Para iterar no mesmo programa, use `--resume out_nome` em vez de abrir chat novo.

## Providers

Gemini é o provider de referência; DeepSeek é parcial; ChatGPT, Qwen,
Claude, Copilot, HuggingChat, Kimi, Mistral e Z.ai são experimentais
(validados só offline/fixture até prova manual no site real logado).
O caminho é o chat direto no navegador, sem API. Se você validar uma
ponte no site real, documente em `skill/references/providers.md` com os
seletores conferidos e a data da validação.

## Regra de ouro

Nunca coloque o código gerado no contexto do agente durante a operação normal.
O veredito compacto basta; leia o arquivo só na revisão manual.
