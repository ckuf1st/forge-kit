---
name: pipeline-forge
description: Orquestra geração de código em provedores web (Gemini, DeepSeek, ChatGPT, Qwen) com spec + testes + gates + revisão, sem trazer o código gerado para o contexto. Use SEMPRE que o usuário pedir para criar programa via pipeline, economizar token com geração externa, usar forge/bridge/loop, comparar provedores de chat para código, ou escrever spec e testes antes de delegar a um modelo. Mesmo que ele não diga "pipeline" — se a intenção é "mandar outro chat programar e eu só valido", esta skill se aplica.
---

# Pipeline Forge

Gera código com um chat web, mantém o código **fora do contexto** e entrega só um veredito compacto. O valor está no contrato: se a spec e os testes estiverem certos, o modelo converge em uma rodada; se estiverem errados, nenhuma quantidade de revisão salva.

## Quando usar

- Usuário quer criar programa "pelo Gemini/DeepSeek/ChatGPT/Qwen" em vez de escrever direto.
- Usuário quer reduzir consumo de token: medir → indexar → consultar → gerar → testar.
- Usuário pede para escrever `spec.md` + testes para uma tarefa e rodar o ciclo.
- Usuário quer comparar convergência entre provedores.

## Mapa do sistema (nesta máquina)

```
C:\Users\user\tools\gemini_bridge\
  gemini_bridge.py      ponte -> Gemini (provider confiável)
  deepseek_bridge.py    ponte -> DeepSeek (parcial)
  chatgpt_bridge.py     ponte -> ChatGPT (experimental)
  qwen_bridge.py        ponte -> Qwen (experimental, modo Coder)
  loop.py               spec -> ponte -> pytest -> ruff -> segurança -> revisão
  forge.py              preflight(spec) + estilo + contexto opcional -> loop
  prompts/              specs
  tests/                testes (o contrato real)
  reports: out_*/, logs_*/, meta.json
```

Se esses arquivos não existirem, crie a estrutura antes de usar o fluxo.

## Regra de ouro

O código gerado **nunca** entra no contexto do agente. Você lê:
- o spec e os testes que escreveu;
- o JSON de veredito do `forge`/`loop` (status, exit, tail curto);
- um arquivo específico **somente** na revisão manual, quando os gates falharam.

Se você abrir `out/*.py` "só para conferir" antes da revisão, a economia de token desaparece.

## Fluxo padrão

1. **Escreva o spec** em `prompts/<nome>_spec.md`. Use as 7 regras do `spec_check`:
   comando claro, estrutura de retorno com `{` e `:`, tratamento de erro, CLI,
   restrição a stdlib, nome de arquivo, >= 200 caracteres. Evite `etc.`,
   `robusto`, `adequado`, `melhor`, `simples` — eles são penalizados.
2. **Escreva os testes primeiro** em `tests/test_<nome>.py`. Eles são o contrato.
   Revisão obrigatória: cada regra do spec precisa ter um teste; nenhum teste
   pode contradizer o spec. Esse foi o maior desperdício de rodadas em toda a
   história do pipeline.
3. **Preflight**: `python forge.py prompts/X_spec.md --tests tests/test_X.py --dry-run`.
   Score < 5? Corrija o spec. Não gaste cota do chat.
4. **Contexto opcional**: se a tarefa depende de arquivos grandes, use o índice
   do `corpus_query.py` com `--context-index` e `--context-terms` em vez de ler
   os arquivos. Orçamento típico: 1.200 tokens de trechos.
5. **Ciclo**: `python forge.py ... --out out_X --logs logs_X --rounds 3`.
   Para outro provider: `--bridge deepseek_bridge.py` (ou chatgpt/qwen).
   Para **iterar no mesmo programa** (ajuste de spec/teste), use
   `--resume out_X` — retoma a conversa anterior pelo `chat_url` gravado no
   `meta.json`, preservando o contexto do código já discutido. Isso vale para
   **todos os providers**: o forge passa `--chat-url` ao bridge escolhido e
   não força conversa nova nem no ChatGPT. Programas diferentes devem começar
   chat novo: misturar contextos confunde o modelo.
   Ressalva: ChatGPT e Qwen já mostraram limites para distinguir turnos em
   conversa contínua. Com `--resume` neles, valide o veredito com atenção e
   volto ao chat novo se a extração começar a devolver código antigo.
6. **Leia só o veredito**:status, score, rodadas, contagem de testes, ruff,
   segurança. Se `ok`, entregue o caminho. Se `failed`, use `logs_X/err_N.txt`
   (cauda do traceback) para decidir: nova rodada ou revisão manual.
7. **Revisão manual**: quando o loop não converge, leia o arquivo gerado,
   corrija, revalide com pytest + ruff e documente a causa.

## Gates (todos precisam passar)

- `pytest`: veredito binário; `-x -q`, timeout padrão 300s.
- `ruff check`: `resolve_lint()` aplica `--fix` antes de considerar falha. Isso
  evita rodadas desperdiçadas com estilo. Não desligue sem motivo.
- Barreira AST: bloqueia imports de processo/rede e `eval`/`exec`/`compile`;
  permite escrita/exclusão de arquivos (programas como `media_dedup` precisam).
  Módulos cuja **função** é executar subprocess (ex.: `kcli_core.py`, um runner)
  devem ser gerados com `forge.py ... --no-security` — o gate é uma proteção,
  não uma proibição absoluta.
- Repetição: hash do conteúdo final da rodada; se idêntico ao anterior, aborta.
- Histórico: `out_X/round_N/` guarda cada versão **depois** do auto-fix.

## Providers — estado real

| Provider | Estado | Uso |
|---|---|---|
| Gemini | confiável | padrão; converge em 1 rodada com spec alinhada |
| DeepSeek | parcial | ciclos curtos; falha em specs grandes |
| ChatGPT | experimental | só prompt único |
| Qwen | experimental | prompt único, mas exige modo Coder |

Detalhes de seletores e marcadores de conclusão em `references/providers.md`.

## Falhas conhecidas e causa real

Antes de trocar heurística por heurística, consulte `references/failures.md`.
Resumo: CAPTCHA exige espera manual (nunca insista); resposta truncada é o
sintoma mais comum e quase sempre vem de marcador de conclusão errado;
`\|` em wikilink do Obsidian e NBSP do Qwen são bugs de extração, não do modelo.

## Economia de token

- `context_budget.py` mede arquivos; `corpus_query.py` devolve trechos.
- Nunca carregue um corpus inteiro para "contextualizar" uma spec.
- `pipeline_digest.py` consolida os resultados sem imprimir código.

## Entrega

Ao final, informe: spec/testes usados, provider, rodadas, contagem de testes,
ruff, caminho do artefato e o que ainda depende de decisão humana. Não inclua
código gerado na resposta.
