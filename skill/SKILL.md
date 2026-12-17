---
name: pipeline-forge
description: Cria programas com o chat web direto no navegador (Gemini e outras 9 pontes, sem API) e valida localmente com pytest, ruff e gates, sem trazer código gerado para o contexto. Use SEMPRE que o usuário pedir para criar programa via pipeline/forge, economizar token com geração externa, escrever spec e testes antes de delegar a um modelo, retomar uma conversa de geração, publicar o resultado no GitHub ou comparar provedores de chat para código. Mesmo que ele não diga "pipeline" — se a intenção é "mandar outro chat programar e eu só valido", esta skill se aplica.
---

# Pipeline Forge

Gera código com um chat web, mantém o código **fora do contexto** e entrega só um veredito compacto. O valor está no contrato: com spec e testes alinhados, o modelo converge em uma rodada; com contrato contraditório, nenhuma revisão resolve.

## Quando usar

- Criar programa "pelo Gemini/DeepSeek/ChatGPT/Qwen" em vez de escrever direto.
- Reduzir token: medir → indexar → consultar → gerar → testar → consolidar.
- Escrever `spec.md` + testes para uma tarefa e rodar o ciclo.
- Iterar no mesmo programa retomando a conversa (`--resume`).
- Publicar os resultados num repositório GitHub com CI.

## Onde está o sistema

Repositório de referência: `https://github.com/ckuf1st/forge-kit` (público).

```
forge-kit/
  setup.py        ponto único de config + login
  pipeline/       bridge_base.py + 10 pontes finas (*_bridge.py),
                  loop.py, forge.py
  prompts/        specs
  tests/          pytest (o contrato real)
  tools/          programas gerados e validados (13)
  skill/          esta skill, references e scripts
  scripts/        validação e utilitários
  .github/workflows/tests.yml   CI: pytest + ruff + compileall
```

Se não houver checkout, use a pasta de trabalho do usuário e crie essa estrutura.

## Regra de ouro

O código gerado **nunca** entra no contexto do agente na operação normal. Você lê:
- a spec e os testes que escreveu;
- o JSON de veredito (status, exit, tail curto);
- um arquivo específico **somente** na revisão manual, quando um gate falhou.

Abrir `out/*.py` "só para conferir" anula a economia de token.

## Fluxo padrão

1. **Setup/login uma vez**: `python setup.py --provider gemini --vault "<path>" --login`.
   Confirma com `python setup.py --check`. Vale para qualquer provider; o vault
   também pode vir de `OBSIDIAN_VAULT`.
2. **Escreva o spec** em `prompts/nome_spec.md` com as sete regras do `spec_check`:
   comando claro, estrutura de retorno com `{` e `:`, tratamento de erro, CLI,
   restrição a stdlib, nome de arquivo, >= 200 caracteres. Evite `etc.`,
   `robusto`, `adequado`, `melhor`, `simples`.
3. **Escreva os testes primeiro** em `tests/test_nome.py`: cada regra da spec
   precisa de um teste e nenhum teste pode contradizer a spec. Esse foi o maior
   desperdício de rodadas já encontrado.
4. **Preflight**: `python pipeline/forge.py prompts/nome_spec.md --tests tests/test_nome.py --dry-run`.
   Score < 5? Corrija a spec antes de gastar cota do chat.
5. **Contexto opcional**: para tarefas que dependem de arquivos grandes, use
   `corpus_query.py` com `--context-index` e `--context-terms` (orçamento típico
   1.200 tokens), nunca carregue o arquivo inteiro.
6. **Ciclo**: `python pipeline/forge.py ... --out out_nome --logs logs_nome --rounds 3`.
   Outro provider: `--bridge deepseek_bridge.py`. Módulo que executa subprocess:
   `--no-security`.
7. **Iterar o mesmo programa**: `--resume out_nome` retoma a conversa pelo
   `chat_url` do `meta.json`. Vale para **todos os providers** — o forge não força
   conversa nova nem no ChatGPT. Programa diferente começa chat novo: misturar
   contextos confunde o modelo. ChatGPT/Qwen têm histórico de extração instável
   em conversa contínua; se o código parecer antigo, rode sem `--resume`.
8. **Leia só o veredito**: status, score, rodadas, testes, ruff, segurança. Se
   falhar, use `logs_nome/err_N.txt` (cauda do traceback) para decidir: nova
   rodada ou revisão manual.
9. **Revisão manual**: quando o loop não converge, leia o arquivo, corrija as
   poucas linhas, revalide com pytest + ruff e documente a causa real.

## Gates

- `pytest`: veredito binário, `-x -q`, timeout 300s configurável.
- `ruff`: `resolve_lint()` aplica `--fix` antes de tratar estilo como falha —
  isso evitou rodadas inteiras desperdiçadas em `I001`/`UP035`.
- Barreira AST: bloqueia imports de processo/rede e `eval`/`exec`/`compile`;
  permite escrita/exclusão de arquivos. Runners legítimos usam `--no-security`.
- Repetição: hash do código final; idêntico ao anterior aborta.
- Histórico: `out_nome/round_N/` guarda a versão **depois** do auto-fix.

## Providers

| Provider | Estado | Uso |
|---|---|---|
| Gemini | confiável | padrão; smoke real OK (2 rounds, 5 passed) |
| DeepSeek | parcial/confiável curto | smoke real OK com prompt fenceado + safety net |
| Claude | confiável | smoke real OK (2 rounds, 5 passed) |
| Mistral | confiável (curto) | smoke real OK (captura/extração OK); ajustar seletores se capturar status |
| Z.ai (GLM) | confiável (curto) | smoke real OK (overlay dismiss + captura OK) |
| ChatGPT, Qwen | experimental | bridges existem; smoke real pendente nesta máquina |
| Copilot, HuggingChat, Kimi | pendente | login/DOM/CAPTCHA bloqueia automação; bridge pronta/experimental |

Caminho: chat direto no navegador, sem API/chave/quota. Login exige sinal
positivo (composer não basta); falha gera diagnóstico em
`out/diagnostics/`; exit 7/8/9/10/11 distinguem rate-limit, zero blocos,
seletor, sessão expirada e envio não confirmado. Medição:
`scripts/economia_chat.py "out_*/meta.json"`.

Seletores e marcadores de conclusão: `references/providers.md`.
Causas de falha: `references/failures.md`.

## Programas já gerados

23 módulos em `tools/*.py` (vault_*, corpus_query, context_*, spec_*,
morning/daily_brief, pipeline_digest, comment_reviewer, csvsume, …) e
`knowledge_cli/` (CLI que unifica seis deles). Specs: 27 em `prompts/`.
Testes: 458.
Use `pipeline_digest.py` para consolidar execuções; `knowledge_cli.py --tools-dir .. list`
para ver o catálogo instalado.

## Validação e publicação

Antes de entregar ou publicar:

```powershell
python -m pytest tests -q
python -m ruff check --select E4,E7,E9,F,I,UP pipeline tools setup.py
python -m compileall -q pipeline tools scripts
```

O CI no GitHub Actions executa exatamente isso em cada push/PR. Para publicar:

```powershell
git init -q; git add -A; git commit -m "..."
gh repo create <nome> --private --source . --push
# sanitize: trocar caminhos pessoais por variáveis, remover perfis e capturas
gh repo edit <dono>/<nome> --visibility public --accept-visibility-change-consequences
gh repo edit <dono>/<nome> --add-topic python --add-topic llm --add-topic automation
```

Sanitização é obrigatória antes de abrir: procurar por `C:\Users\`, e-mail,
telefone, perfis Chrome e `forge.config.json`. O CI pega caminhos absolutos que
só funcionam na máquina de origem.

## Entrega

Informe: spec/testes usados, provider, rodadas, contagem de testes, ruff,
caminho do artefato, validação observada e o que depende de decisão humana.
Nunca inclua código gerado na resposta.
