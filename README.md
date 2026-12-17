# forge-kit

[![tests](https://github.com/ckuf1st/forge-kit/actions/workflows/tests.yml/badge.svg)](https://github.com/ckuf1st/forge-kit/actions/workflows/tests.yml)

Pipeline para gerar código com o chat web direto no navegador (sem API,
sem chave, sem ficar refém de quota) e validar localmente **sem trazer o código gerado para o contexto do agente**. O contrato é simples: você escreve a spec e os testes; o modelo escreve o código; o pytest, o ruff e a barreira de segurança decidem se serve.

**Estado atual:** 23 módulos em `tools/*.py` (+ `knowledge_cli/`), 27 specs,
458 testes verdes. São 10 pontes web-chat sobre uma base comum
(`pipeline/bridge_base.py` + `ProviderSpec` por provider). Gemini é a
referência; DeepSeek é parcial; as outras 8 são experimentais e, nesta
fase, validadas **só offline** (fixtures/fakes/DOM sintético) até validação
manual no site real logado (detalhes abaixo).

## Por que existe

Pedir ao agente para escrever um programa custa caro em tokens — não pelo código em si, mas pelo loop de ler, editar, executar e corrigir. Aqui esse loop acontece fora: o chat escreve em disco, a máquina roda os testes, e o agente lê só o veredito.

```
spec.md + testes  →  forge.py  →  ponte web  →  out/  →  pytest → ruff → segurança
                                                       ↓
                                              JSON compacto (~200 tokens)
```

## Estrutura

```
pipeline/   bridge_base.py + 10 pontes finas (*_bridge.py), loop.py, forge.py
prompts/    specs de cada programa gerado
tests/      testes pytest (o contrato real)
tools/      programas gerados e validados
scripts/    orquestradores e utilitários
skill/      skill portável para OpenCode/Claude (pipeline-forge)
examples/   exemplo e2e offline + fixtures/ (DOM simulado por provider)
```

## Instalação e login (ponto único)

```powershell
python -m pip install playwright ruff pytest
python -m playwright install chromium

# grava a config e abre a janela de login do provider
python setup.py --provider gemini --vault "C:/meu/vault" --login

# depois, a qualquer momento:
python setup.py --check
```

`setup.py` é o único ponto de entrada. Ele grava `forge.config.json` (ignorado
pelo git) com provider, vault e timeout; com `--login` abre a ponte correspondente,
espera o login automático e termina com um `--dry-run` confirmando a sessão.
O vault também pode vir da variável `OBSIDIAN_VAULT` em vez de `--vault`.

## Uso

```powershell
# 1) escreva prompts/minha_spec.md e tests/test_minha_spec.py

# 2) preflight: não gasta cota do chat
python pipeline/forge.py prompts/minha_spec.md --tests tests/test_minha_spec.py --dry-run

# 3) ciclo completo
python pipeline/forge.py prompts/minha_spec.md --tests tests/test_minha_spec.py `
  --out out_minha --logs logs_minha --rounds 3
```

Saída típica:

```json
{"status": "ok", "exit": 0, "score": 7,
 "tail": "...ruff: 2 correcao(oes) automatica(s)... OK (pytest 11 passed)..."}
```

### Com outro provider

```powershell
python pipeline/forge.py prompts/spec.md --tests tests/test_spec.py `
  --bridge deepseek_bridge.py --out out_ds --logs logs_ds
```

Módulos que executam subprocess precisam de `--no-security` (é o caso do runner do `knowledge_cli`).

Para iterar no mesmo programa, **retome a conversa** em vez de abrir outro chat:

```powershell
python pipeline/forge.py prompts/spec.md --tests tests/test_spec.py `
  --out out_v2 --logs logs_v2 --resume out_v1
```

Funciona para qualquer provider: o forge lê o `chat_url` do `meta.json` anterior
e passa `--chat-url` ao bridge, sem forçar conversa nova. Programas diferentes
devem começar chat novo. O baseline pré-envio impede capturar a resposta
anterior no resume; se o código devolvido parecer antigo mesmo assim, rode
sem `--resume` e guarde o diagnóstico de `out/diagnostics/`.

## Ferramentas geradas

| Ferramenta | Função |
|---|---|
| `vault_index.py` | indexa notas Markdown: frontmatter, wikilinks, tags, links quebrados |
| `vault_graph.py` | grafo de wikilinks: hubs, órfãs, componentes conexas e export Mermaid |
| `vault_daily.py` | briefing das notas modificadas num dia, com orçamento de tokens |
| `morning_brief.py` | briefing consolidado de vault, pipeline, erros e contexto pesado |
| `vault_health.py` | score 0-100 do vault: links, órfãs, fragmentação, tags e arquivos grandes |
| `review_queue.py` | fila priorizada de revisão (órfãs, links quebrados, tags, arquivos grandes) |
| `orphan_linker.py` | sugere/aplica links para notas órfãs por similaridade (Jaccard título+tags) |
| `frontmatter_fix.py` | normaliza frontmatter (tags, chaves vazias, duplicatas) com dry-run/apply |
| `spec_factory.py` | gera spec + testes alinhados a partir de uma descrição curta |
| `corpus_query.py` | recupera trechos de corpora grandes com orçamento de tokens |
| `context_budget.py` | mede tokens por arquivo (última medição: 21.748 `.md`, 28,9M tokens, 1.605 acima de 2.000) |
| `context_slim.py` | normaliza whitespace de forma verificável (baixo ganho) |
| `media_dedup.py` | encontra duplicatas por hash, com dry-run |
| `log_triage.py` | agrupa erros de log por assinatura |
| `spec_check.py` | pontua a spec antes de gastar cota |
| `fix_links.py` | sugere correções para links quebrados |
| `link_fixer.py` | planeja e aplica correções seguras de wikilinks (dry-run, backup, min-ratio) |
| `link_audit.py` | audita links quebrados, auto-referência, ambíguos e externos sem modificar arquivos |
| `outlier_report.py` | detecta outliers por IQR |
| `pipeline_digest.py` | consolida todas as execuções num relatório |
| `comment_reviewer.py` | revisão de comentários |
| `csvsume.py` | resumo de CSV |
| `daily_brief.py` | briefing diário |
| `knowledge_cli/` | CLI única que unifica budget, dedup, digest, index, outliers e slim |

```powershell
cd tools/knowledge_cli
python knowledge_cli.py --tools-dir .. list
python knowledge_cli.py --tools-dir .. --path "$env:OBSIDIAN_VAULT" --out-dir .\out doctor
```

Grafo do vault (a partir do JSON do `vault_index`):

```powershell
python tools/vault_graph.py out/vault_index.json --out out/graph.json --mermaid out/graph.mmd

# remove páginas de índice do grafo (README, índice, index_*, pagina_123, page-12)
python tools/vault_graph.py out/vault_index.json --exclude-index --out out/graph_clean.json

# detecta índices pelo conteúdo (densidade de links) em vez do nome
python tools/vault_graph.py out/vault_index.json --exclude-index content
```

Briefing diário e briefing consolidado:

```powershell
python tools/vault_daily.py "$env:OBSIDIAN_VAULT" --out out/daily.json --budget 800
python tools/pipeline_digest.py . --out out/digest.json

# saúde atual: só a última execução de cada programa, usando a última rodada
python tools/pipeline_digest.py . --latest --final
python tools/morning_brief.py --daily out/daily.json --digest out/digest.json `
  --budget-json out/context_budget.json --limit 900
```

O `morning_brief.py` aceita também `--triage` e `--out`; os quatro arquivos são
opcionais e faltando viram `{}`. A saída já está em texto curto, pronta para
ser enviada pelo Hermes/WhatsApp.

Num vault real de 21.748 notas (incluindo `_duplicatas_antigas_Livros`): 82.907
arestas, 537 órfãs, 633 componentes; o maior hub tem 1.927 ligações.
Com `--exclude-index` (por nome): 21.672 nós, 52.830 arestas, 847 órfãs,
955 componentes — o hub `README.md` some.
Com `--exclude-index content` (densidade **ou** 200+ links): 21.705 nós,
53.716 arestas, 536 órfãs, 632 componentes. O `.mmd` abre direto no Mermaid
Live Editor.

## Providers

O caminho é o **chat direto no navegador** — sem API, sem chave, sem
cartão, sem quota de tier gratuito. As 10 pontes compartilham a base
(`bridge_base.py`): baseline pré-envio, login por sinal positivo (a caixa
de texto não basta), seletores ordenados, envio confirmado com 1 retry
seguro, diagnóstico em falha (`out/diagnostics/`) e exit codes próprios
(7 rate-limit/erro, 8 zero blocos, 9 seletor, 10 sessão expirada,
11 envio não confirmado).

| Provider | Estado | Validação nesta fase |
|---|---|---|
| Gemini | confiável; usado em todas as validações longas | offline/fixture |
| DeepSeek | parcial; ciclos curtos funcionam | offline/fixture |
| ChatGPT | experimental | offline/fixture |
| Qwen | experimental; modo Coder em chat novo | offline/fixture |
| Claude | experimental | offline/fixture |
| Copilot | experimental | offline/fixture |
| HuggingChat | experimental | offline/fixture |
| Kimi | experimental | offline/fixture |
| Mistral | experimental | offline/fixture |
| Z.ai | experimental | offline/fixture |

"Offline/fixture" = testes com fakes de página e DOM sintético sobre
`examples/fixtures/fake_<provider>.html`; **nenhum seletor foi validado
contra o site real nesta fase**. Antes de usar uma ponte experimental de
verdade, valide manualmente logado (checklist em
`skill/references/providers.md`). Todas as 10 estão registradas no
`setup.py --provider`.

Medição do caminho chat (tempo/rodadas/chars/aprovação, sem baseline de
preço de API inventado — a economia é não pagar token/quota):

```powershell
python scripts/economia_chat.py "out_*/meta.json"
```

Detalhes de seletores em `skill/references/providers.md`; causas de falha
em `skill/references/failures.md`.

## Validação

```powershell
python -m pytest tests -q
python -m ruff check --select E4,E7,E9,F,I,UP pipeline tools setup.py
python -m compileall -q pipeline tools scripts

# equivalente em PowerShell:
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\validate_all.ps1
```

O GitHub Actions roda pytest, ruff e compilação a cada push/PR (badge no topo).
Validação atual: **458 testes**, ruff limpo no escopo do CI
(`pipeline tools setup.py`), 23 módulos em `tools/` + `knowledge_cli/`.

## Contrato de economia de token

- Nunca abra o código gerado para "conferir" — leia o veredito.
- Use `spec_check`/`preflight_pair` antes de cada ciclo.
- Use `corpus_query` em vez de carregar arquivos grandes como contexto.
- Se spec e teste se contradizem, nenhuma rodada resolve: corrija o contrato.

## Licença

MIT.
