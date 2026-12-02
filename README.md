# forge-kit

[![tests](https://github.com/ckuf1st/forge-kit/actions/workflows/tests.yml/badge.svg)](https://github.com/ckuf1st/forge-kit/actions/workflows/tests.yml)

Pipeline para gerar código com o chat do Gemini e validar localmente **sem trazer o código gerado para o contexto do agente**. O contrato é simples: você escreve a spec e os testes; o modelo escreve o código; o pytest, o ruff e a barreira de segurança decidem se serve.

**Estado atual:** 20 ferramentas geradas, 24 specs, 348 testes verdes. Gemini é o provider confiável; os demais são experimentais (detalhes abaixo).

## Por que existe

Pedir ao agente para escrever um programa custa caro em tokens — não pelo código em si, mas pelo loop de ler, editar, executar e corrigir. Aqui esse loop acontece fora: o chat escreve em disco, a máquina roda os testes, e o agente lê só o veredito.

```
spec.md + testes  →  forge.py  →  ponte web  →  out/  →  pytest → ruff → segurança
                                                       ↓
                                              JSON compacto (~200 tokens)
```

## Estrutura

```
pipeline/   bridges (Gemini, DeepSeek, ChatGPT, Qwen), loop.py, forge.py
prompts/    specs de cada programa gerado
tests/      testes pytest (o contrato real)
tools/      programas gerados e validados
scripts/    orquestradores e utilitários
skill/      skill portável para OpenCode/Claude (pipeline-forge)
examples/   amostras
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
devem começar chat novo. ChatGPT e Qwen têm histórico de extração instável em
conversa contínua — se o código devolvido parecer antigo, rode sem `--resume`.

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
| `morning_brief.py` | briefing único a partir dos JSONs diário/digest/triage/budget |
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

| Provider | Estado |
|---|---|
| Gemini | confiável; usado em todas as validações longas |
| DeepSeek | parcial; ciclos curtos funcionam |
| ChatGPT | experimental; prompt único |
| Qwen | experimental; exige modo Coder |

Detalhes de seletores em `skill/references/providers.md`; causas de falha em `skill/references/failures.md`.

## Validação

```powershell
python -m pytest tests -q
python -m ruff check --select E4,E7,E9,F,I,UP pipeline tools setup.py
python -m compileall -q pipeline tools scripts

# equivalente em PowerShell:
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\validate_all.ps1
```

O GitHub Actions roda pytest, ruff e compilação a cada push/PR (badge no topo).
Na máquina de origem: **348 testes**, ruff limpo, 20 ferramentas.

## Contrato de economia de token

- Nunca abra o código gerado para "conferir" — leia o veredito.
- Use `spec_check`/`preflight_pair` antes de cada ciclo.
- Use `corpus_query` em vez de carregar arquivos grandes como contexto.
- Se spec e teste se contradizem, nenhuma rodada resolve: corrija o contrato.

## Licença

MIT.
