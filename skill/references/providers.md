# Seletores e marcadores por provider

Validados em 26–28/11/2026. A UI muda; trate estes valores como ponto de partida,
não como verdades eternas. Sempre valide com um prompt mínimo antes do ciclo.

## Gemini (`gemini_bridge.py`) — confiável

- URL: `https://gemini.google.com/app`
- Entrada: `div[contenteditable="true"][role="textbox"]` em `rich-textarea`
- Envio: `button[aria-label="Enviar mensagem"]`
- Streaming: `button[aria-label="Parar resposta"]`
- Resposta: `<model-response>` → `.markdown` → `<code-block>` → `<code>`
- Login: `a[href*="SignOutOptions"]`
- Observação: detector que usava só a caixa de texto dava falso positivo na
  página deslogada. CAPTCHA: `captcha.png`, espera manual, exit 6.

## DeepSeek (`deepseek_bridge.py`) — parcial

- URL: `https://chat.deepseek.com/`
- Entrada: `textarea[placeholder="Mensagem para DeepSeek"]`
- Envio: o div "send" não dispara; o confiável é `Enter`
- Resposta: `[class*="ds-message"]` **filtrado por conter `[class*="markdown"]`**
  (sem esse filtro, uma resposta vira 3 nós e a contagem de rodapés quebra)
- Código: `<pre>` sem `<code>` interno
- Login: sidebar "Nova conversa"; "Fazer login"/"Inscrever-se" devem sumir
- Conclusão: contar rodapés `Gerado por IA` >= mensagens do assistant

## ChatGPT (`chatgpt_bridge.py`) — experimental

- URL: `https://chatgpt.com/`
- Entrada: `div[contenteditable][role="textbox"]` (ProseMirror)
- Envio: `button[aria-label="Enviar"]` (apenas "Enviar", sem "prompt")
- Código: `.cm-scroller.chatgpt-code-scrollport` (CodeMirror virtualizado)
- Resposta: transcript `ChatGPT disse: ...`
- Comando de limpeza do compositor antes de inserir: `Control+A` + `Backspace`
- Limitação: transcript sem limite de turno estável; CodeMirror virtualiza
  linhas. Vale só para prompt único curto.

## Qwen (`qwen_bridge.py`) — experimental

- URL: `https://chat.qwen.ai/`
- Entrada: `textarea.message-input-textarea`
- Envio: o div "send" não dispara; `Enter` funciona
- **Modo Coder obrigatório**: clique no item "Coder" da sidebar (`JS_CODER`)
- Código: `pre.qwen-markdown-code` → `.qwen-markdown-code-body`
- Normalização: substituir NBSP `U+00A0` por espaço; remover zero-width
- Login: ausência de "Fazer login"/"Inscrever-se" no texto da página

## Regra prática

Se o provider não expõe um sinal de "resposta terminou" que você consegue
contar de forma determinística (rodapé, botão de parar, elemento final),
não tente automatizar o ciclo multi-rodada. Use o Gemini.
