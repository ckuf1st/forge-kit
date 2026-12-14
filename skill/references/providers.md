# Seletores e marcadores por provider

**Premissa:** chat direto no navegador é o caminho principal, para não
ficar refém de API — sem chave, sem cartão, sem quota. Não há gerador via
API neste projeto.

**Estado honesto (fase das pontes, 14/12/2026):** as 10 pontes rodam
sobre `pipeline/bridge_base.py` (lógica única) + um `ProviderSpec`
declarativo por provider no `*_bridge.py` fino. Nesta fase **nenhum
seletor foi validado contra site vivo**: a validação é offline — fakes de
página rodando o `run()` inteiro, fixtures em
`examples/fixtures/fake_<provider>.html` e os JS de estado/extração/login
avaliados contra DOM sintético (Node, `tests/dom_harness.js`). Seletor
inferido está marcado experimental abaixo e no spec. Gemini/DeepSeek/
ChatGPT/Qwen tinham validação manual anterior (26–28/11/2026); as 6
novas (Claude, Copilot, HuggingChat, Kimi, Mistral, Z.ai) nunca foram
validadas ao vivo.

Regras comuns da base: seletores do composer e da resposta são listas
**ordenadas** tentadas em sequência (não união CSS); a resposta é o
**último turno do assistente**, excluindo mensagem do usuário e bloco de
thinking; login exige **sinal positivo específico** (composer visível não
basta); baseline pré-envio impede capturar a resposta antiga no resume;
envio é confirmado (composer esvaziou ou resposta começou) com **1 retry
seguro** só se nada começou; falha gera diagnóstico em
`out/diagnostics/` (JSON com estado + esqueleto do DOM, sem texto da
conversa, + screenshot). Exit codes: 7 erro/rate-limit, 8 zero blocos em
`--split`, 9 seletor não achado, 10 sessão expirada na espera, 11 envio
não confirmado, 12 erro inesperado (2 login, 3 timeout, 4 vazio, 5 sem
prompt, 6 CAPTCHA).

## Gemini (`gemini_bridge.py`) — confiável, validado só offline nesta fase

- URL: `https://gemini.google.com/app` · perfil `.profile`
- Entrada: `div[contenteditable][role=textbox]`, depois `rich-textarea …`
- Resposta: `<model-response>` → `.markdown` → `<code-block>` → `<code>`;
  thinking `model-thoughts` excluído
- Login: link `SignOutOptions`/avatar da conta Google
- Fim: texto estável sem botão Stop/`model-thoughts[aria-busy]`

## DeepSeek (`deepseek_bridge.py`) — parcial, offline/fixture

- URL: `https://chat.deepseek.com/` · perfil `.profile_deepseek`
- Entrada: `textarea#chat-input` primeiro
- Resposta: `[class*="ds-message"]` exigindo descendente markdown;
  thinking `[class*="think"]` excluído (seletor inferido)
- Login: avatar/user-info/logout ou sidebar "Nova conversa" (inferido)
- Fim: rodapé novo `Gerado por IA` vs. baseline (fallback com warning)

## ChatGPT (`chatgpt_bridge.py`) — experimental, offline/fixture

- URL: `https://chatgpt.com/` · perfil `.profile_chatgpt`
- Entrada: `#prompt-textarea` primeiro; hook limpa o compositor
  (Ctrl+A/Backspace) antes de inserir
- Resposta: último `[data-message-author-role="assistant"]` (atributo
  legítimo aqui); código dos `.cm-scroller` **desse turno** (antes era a
  página inteira); settle mínimo 8 s
- Login: `[data-testid="profile-button"]`/account/logout — texto "new
  chat" na página não basta mais

## Qwen (`qwen_bridge.py`) — experimental, offline/fixture

- URL: `https://chat.qwen.ai/` · perfil `.profile_qwen`
- Entrada: `textarea#chat-input`/`textarea.message-input-textarea`
- Hook: clique em "Coder" **só em chat novo** (em resume podia navegar
  para fora da conversa); Enter não é mais incondicional — vale a
  confirmação de envio da base
- Código: `pre.qwen-markdown-code` → `.qwen-markdown-code-body`;
  normalização NBSP/zero-width, rótulo e números de linha removidos
- Login: avatar/sidebar; `hasSignIn` só por botão/link de rótulo exato e
  não veta com sinal positivo (corrige o falso negativo da regex no
  corpo inteiro)
- Fim: rodapé novo vs. baseline (fallback com warning)

## Claude (`claude_bridge.py`) — experimental, offline/fixture

- URL: `https://claude.ai/new` · perfil `.profile_claude`
- Entrada: `div[contenteditable].ProseMirror` primeiro
- Resposta: `[class*="font-claude-message"]`, `[data-is-streaming]`,
  `[class*="assistant-message"]` (sem `article` genérico; inferido)
- Login: avatar/account/settings (inferido, não validado ao vivo);
  removido o `hasAvatar || hasInput`
- Fim: estável + ações (Copy/Regenerate) no turno; não exige código

## Copilot (`copilot_bridge.py`) — experimental, offline/fixture

- URL: `https://copilot.com/` · perfil `.profile_copilot`
- Entrada: `[data-testid*="composer"]` primeiro, `textarea` puro por último
- Resposta: `[data-content="ai-message"]` e variantes (inferido)
- Login: profile/avatar/account/logout (inferido); removido
  `onCopilot && hasInput` e o mascaramento de `hasSignIn`
- Fim: estável + ações no turno (complete não é mais tautológico)

## HuggingChat (`huggingchat_bridge.py`) — experimental, offline/fixture

- URL: `https://huggingface.co/chat/` · perfil `.profile_huggingchat`
- Entrada: `textarea[placeholder*="Ask"]` primeiro
- Resposta: `[data-message-role="assistant"]` e variantes (inferido);
  removido `data-message-author-role`, que é atributo do ChatGPT
- Login: avatar/settings/logout do HF (inferido); sem `|| hasInput`

## Kimi (`kimi_bridge.py`) — experimental, offline/fixture

- URL: `https://www.kimi.com/` · perfil `.profile_kimi`
- Entrada: `[class*="chat-input"] textarea` primeiro (input próprio; o
  `textarea#chat-input` copiado do DeepSeek saiu também do login)
- Resposta: `[class*="assistant"]` e variantes (inferido); thinking
  excluído (inferido)
- Login: avatar/user-info/logout (inferido)
- Fim: estável + ações no turno — não conta mais a marca "Kimi" na UI

## Mistral (`mistral_bridge.py`) — experimental, offline/fixture

- URL: `https://chat.mistral.ai/chat` · perfil `.profile_mistral`
- Entrada: contenteditable textbox primeiro, `textarea` por último
- Resposta: `[data-message-role="assistant"]` e variantes (inferido);
  removido `data-message-author-role`
- Login: avatar/settings/account/logout (inferido); sem `|| hasInput`

## Z.ai (`zai_bridge.py`) — experimental, offline/fixture

- URL: `https://chat.z.ai/` · perfil `.profile_zai`
- Entrada: contenteditable textbox primeiro
- Hook: fecha overlays/onboarding com regex **ancorada**
  (`^(close|fechar|got it|entendi|skip|pular|dismiss|×|✕|x)$`) — o `x`
  solto antigo casava com qualquer botão com a letra x
- Resposta: `[data-message-role="assistant"]` e variantes (inferido);
  removido `data-message-author-role`
- Login: avatar/account/logout (inferido; sem `[class*="user"]`
  genérico); sem `|| hasInput`

## Checklist de validação manual (uma ponte por vez, logado)

1. `python setup.py --provider <nome> --vault "<path>" --login` e
   confirme que o login só é detectado **depois** de logar (deslogado,
   `--dry-run` tem de falhar com exit 2, não dizer `ready`).
2. Prompt mínimo pedindo um arquivo (`app.py` com `x = 42`) em chat novo:
   confira `meta.json` (provider, telemetria, sem warning) e o arquivo.
3. Segunda rodada com `--chat-url` da primeira (resume): a resposta nova
   tem de ser capturada, não a antiga.
4. Peça resposta só-texto com `--split`: exit 8 esperado. Se der rate
   limit de verdade, exit 7 — nunca sucesso com texto de erro.
5. Se algo falhar, guarde `out/diagnostics/*.json` (+ screenshot): é a
   evidência para corrigir o seletor no spec. Anote aqui a data e o que
   foi conferido; só então a ponte sai de experimental.

## Regra prática

Se o provider não expõe um sinal de "resposta terminou" contável
(rodapé, botão de parar, ações no turno), a base aceita por estabilidade
longa **com warning** — trate warning como captura duvidosa, não sucesso
limpo. Na dúvida, use o Gemini.
