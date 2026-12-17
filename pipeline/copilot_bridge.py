#!/usr/bin/env python3
"""copilot_bridge.py — ponte fina para o chat web do Copilot.

Toda a logica vive em bridge_base.py; aqui so o ProviderSpec.
Login honesto (sem onCopilot&&hasInput, hasSignIn nao mascarado); complete nao tautologico.
Estado: experimental; validada so offline/fixture nesta fase. Seletores NAO validados contra site vivo
nesta fase (validacao offline: fixtures/fakes/DOM sintetico).
"""

from bridge_base import Bridge as _BaseBridge
from bridge_base import ProviderSpec, main_for, spec_js

JS_LOGGED = r"""
() => {
  const hasAvatar = !!document.querySelector('[data-testid*="profile"], [class*="avatar"], img[alt*="profile" i], button[aria-label*="Account"], a[href*="logout"], a[href*="signout"]');
  const hasSignIn = [...document.querySelectorAll('a, button')].some(e => {
    const t = ((e.innerText || '') + ' ' +
               (e.getAttribute('aria-label') || '')).trim().toLowerCase();
    return t === 'log in' || t === 'sign in' || t === 'entrar' || t === 'fazer login';
  });
  const onAccounts = /login\.live|login\.microsoftonline|accounts\.google|signin|signup|oauth/.test(location.href.toLowerCase());
  const hasInput = !!document.querySelector('textarea, div[contenteditable="true"], [data-testid*="composer"]');
  return { logged: hasAvatar && !onAccounts, hasAvatar, hasSignIn,
           onAccounts, hasInput, url: location.href };
}
"""

SPEC = ProviderSpec(
    name='copilot', label='Copilot',
    url='https://copilot.com/', profile='.profile_copilot',
    sel_input=('[data-testid*="composer"] textarea', '[data-testid*="composer"] [contenteditable="true"]', 'textarea[placeholder]', 'div[contenteditable="true"][role="textbox"]', 'textarea'),
    response_selectors=('[data-content="ai-message"]', '[data-testid*="ai-message"]', '[class*="ai-message"]'),
    text_selectors=('[class*="markdown"]', '.markdown', '.prose'),
    code_selectors=('pre',),
    thinking_selectors=('[class*="thinking"]', '[class*="reasoning"]'),
    complete_mode='marker',
    experimental=True, status='experimental; validada so offline/fixture nesta fase',
    login_signal='profile/avatar/account/logout Microsoft (inferido)',
    js_logged=JS_LOGGED,
)

COPILOT_URL = SPEC.url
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
