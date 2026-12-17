#!/usr/bin/env python3
"""kimi_bridge.py — ponte fina para o chat web do Kimi.

Toda a logica vive em bridge_base.py; aqui so o ProviderSpec.
complete nao conta mais a marca Kimi na UI; thinking excluido (inferido).
Estado: experimental; validada so offline/fixture nesta fase. Seletores NAO validados contra site vivo
nesta fase (validacao offline: fixtures/fakes/DOM sintetico).
"""

from bridge_base import Bridge as _BaseBridge
from bridge_base import ProviderSpec, main_for, spec_js

JS_LOGGED = r"""
() => {
  const hasAvatar = !!document.querySelector('[class*="avatar"], [class*="user-info"], a[href*="logout"], button[aria-label*="Conta"], button[aria-label*="Account"]');
  const hasSignIn = [...document.querySelectorAll('a, button')].some(e => {
    const t = ((e.innerText || '') + ' ' +
               (e.getAttribute('aria-label') || '')).trim().toLowerCase();
    return t === 'log in' || t === 'sign in' || t === 'entrar' || t === 'fazer login';
  });
  const onAccounts = /login|auth|accounts\./.test(location.hostname) && !location.hostname.includes('kimi');
  const hasInput = !!document.querySelector('[class*="chat-input"] textarea, textarea[placeholder], div[contenteditable="true"]');
  return { logged: hasAvatar && !onAccounts, hasAvatar, hasSignIn,
           onAccounts, hasInput, url: location.href };
}
"""

SPEC = ProviderSpec(
    name='kimi', label='Kimi',
    url='https://www.kimi.com/', profile='.profile_kimi',
    sel_input=('[class*="chat-input"] textarea', '[data-testid*="input"] textarea', 'textarea[placeholder]', 'div[contenteditable="true"][role="textbox"]', 'textarea'),
    response_selectors=('[class*="assistant"]', '[class*="segment-assistant"]', '[class*="message-assistant"]'),
    text_selectors=('[class*="markdown"]', '.markdown', '.markdown-body'),
    code_selectors=('pre',),
    thinking_selectors=('[class*="thinking"]', '[class*="reasoning"]'),
    complete_mode='marker',
    experimental=True, status='experimental; validada so offline/fixture nesta fase',
    login_signal='avatar/user-info/logout (inferido); input proprio, nao copiado do DeepSeek',
    js_logged=JS_LOGGED,
)

KIMI_URL = SPEC.url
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
