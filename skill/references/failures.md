# Falhas reais encontradas (e o que era de fato)

Ordem de suspeita quando o pipeline não converge. Quase sempre é contrato ou
extração, não o modelo.

## 1. Teste contradiz o spec

Sintoma: todas as rodadas falham no mesmo teste, com valores diferentes.
Exemplo real: spec dizia que linhas começando com `#` são headings, mas o teste
usava `#x` esperando que fosse tag. O modelo acertava; o teste estava errado.
Ação: revisar spec e teste lado a lado **antes** de rodar.

## 2. Rodada extra só por estilo

Sintoma: `pytest` passa na rodada 1, mas o loop continua por `I001`/`UP035`.
`resolve_lint()` no `loop.py` já aplica `ruff --fix` antes da falha. Se ainda
aparecer, verifique se o arquivo está no `meta.json` (`files`) — arquivo fora
da lista não é escaneado.

## 3. Código truncado

Sintoma: `SyntaxError: '{' was never closed`, `NoneType is not subscriptable`.
Causa: ponte aceitou a resposta antes do fim. Verifique o marcador de fim do
provider em `references/providers.md`. Evite "texto estabilizou por 3s" como
critério único: streaming faz pausas longas.

## 4. Falso positivo de login

Sintoma: `--login` detecta login mas os prompts não são enviados.
Causa: elementos de UI presentes deslogado (Gemini: caixa de texto; Qwen:
sidebar "Nova Conversa"). Use sinal negativo explícito: presença de
"Fazer login"/"Inscrever-se" ou ausência de link de conta.

## 5. CAPTCHA/desafio

A ponte salva `captcha_*.png`, espera resolução manual e sai com exit 6.
Nunca tente burlar. Se expirar, reabra o login.

## 6. Erros de extração comuns

- **NBSP (Qwen)**: `U+00A0` em vez de espaço gera `invalid-syntax` no ruff.
  Normalize `\\u00a0` → espaço.
- **CodeMirror virtualizado (ChatGPT)**: `innerText` traz só o viewport.
- **Wikilink com `\|` (Obsidian)**: o backslash é escape do alias; remova-o
  do alvo ou uma nota válida aparece como link quebrado (10 falsos positivos
  reais no vault).
- **Caminho/âncora em wikilink**: `[[Pasta/Nota#secao|Alias]]` resolve pelo
  último componente antes de `#`.

## 7. Repetição sem aprendizado

Se a rodada N devolve código idêntico à N-1, o digest por hash aborta. Isso
é correto: reenviar o mesmo prompt ao mesmo modelo não muda nada. Mude o
contrato (spec/teste), não o número de rodadas.

## 8. Provider web não confiável

ChatGPT e DeepSeek falharam em specs grandes por falta de sinal determinístico
de conclusão. Não substitua heurística por heurística indefinidamente: migre
para o Gemini ou para API paga.
