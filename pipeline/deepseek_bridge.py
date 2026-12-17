#!/usr/bin/env python3
"""deepseek_bridge.py — ponte fina para o chat web do DeepSeek.

Toda a logica vive em bridge_base.py; aqui so o ProviderSpec.
complete por rodape novo vs baseline; thinking excluido (seletor inferido).
Estado: parcial; validada so offline/fixture nesta fase. Seletores NAO validados contra site vivo
nesta fase (validacao offline: fixtures/fakes/DOM sintetico).
"""

from bridge_base import Bridge as _BaseBridge
from bridge_base import ProviderSpec, main_for, spec_js

JS_LOGGED = r"""
() => {
  const lower = (document.body.innerText || '').toLowerCase();
  const sidebar = lower.includes('nova conversa') || lower.includes('new chat');
  const hasAvatar = sidebar || !!document.querySelector(
    '[class*="avatar"], [class*="user-info"], a[href*="logout"], ' +
    'button[aria-label*="Conta"], button[aria-label*="Account"]');
  const hasSignIn = [...document.querySelectorAll('a, button')].some(e => {
    const t = ((e.innerText || '') + ' ' +
               (e.getAttribute('aria-label') || '')).trim().toLowerCase();
    return t === 'log in' || t === 'sign in' || t === 'entrar' ||
           t === 'login' || t === '登录';
  });
  const onAccounts = /login|auth|accounts\./.test(location.hostname) &&
                     !location.hostname.includes('deepseek');
  const hasInput = !!document.querySelector(
    'textarea#chat-input, textarea[placeholder], div[contenteditable="true"]');
  return { logged: hasAvatar && !onAccounts, hasAvatar, hasSignIn,
           onAccounts, hasInput, url: location.href };
}
"""

SPEC = ProviderSpec(
    name='deepseek', label='DeepSeek',
    url='https://chat.deepseek.com/', profile='.profile_deepseek',
    sel_input=('textarea#chat-input', 'textarea[placeholder]', 'div[contenteditable="true"][role="textbox"]', 'div[contenteditable="true"]'),
    response_selectors=('[class*="ds-message"]',),
    text_selectors=('.ds-markdown', '[class*="markdown"]'),
    code_selectors=('pre',),
    thinking_selectors=('[class*="think"]', '[class*="reasoning"]'),
    response_requires='[class*="markdown"]',
    footer_pattern='Gerado por IA|AI-generated|由AI生成',
    complete_mode='footer',
    experimental=True, status='parcial; validada so offline/fixture nesta fase',
    login_signal='avatar/user-info/logout ou sidebar "Nova conversa" (inferido)',
    js_logged=JS_LOGGED,
)

DEEPSEEK_URL = SPEC.url
SEL_INPUT = SPEC.sel_input
_JS = spec_js(SPEC)
JS_STATE, JS_EXTRACT = _JS["JS_STATE"], _JS["JS_EXTRACT"]
JS_CHALLENGE, JS_CONTINUE = _JS["JS_CHALLENGE"], _JS["JS_CONTINUE"]
JS_SEND, JS_COMPOSER = _JS["JS_SEND"], _JS["JS_COMPOSER"]


class Bridge(_BaseBridge):
    """Compat: Bridge(args), como nas versoes copiadas."""

    def __init__(self, args):
        super().__init__(SPEC, args)


def main(argv=None) -> int:
    return main_for(SPEC, argv)


if __name__ == "__main__":
    raise SystemExit(main())
