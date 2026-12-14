#!/usr/bin/env python3
"""mistral_bridge.py — ponte fina para o chat web do Mistral.

Toda a logica vive em bridge_base.py; aqui so o ProviderSpec.
Removido data-message-author-role; login honesto; complete nao tautologico.
Estado: experimental; validada so offline/fixture nesta fase. Seletores NAO validados contra site vivo
nesta fase (validacao offline: fixtures/fakes/DOM sintetico).
"""

from bridge_base import Bridge as _BaseBridge
from bridge_base import ProviderSpec, main_for, spec_js

JS_LOGGED = r"""
() => {
  const hasAvatar = !!document.querySelector('[class*="avatar"], img[class*="avatar"], a[href*="/settings"], button[aria-label*="Account"], a[href*="logout"]');
  const hasSignIn = [...document.querySelectorAll('a, button')].some(e => {
    const t = ((e.innerText || '') + ' ' +
               (e.getAttribute('aria-label') || '')).trim().toLowerCase();
    return t === 'log in' || t === 'sign in' || t === 'entrar' || t === 'login' || t === 'sign up' || t === 'se connecter';
  });
  const onAccounts = /login|auth|accounts\.|signin|signup|oauth/.test(location.href.toLowerCase());
  const hasInput = !!document.querySelector('textarea, div[contenteditable="true"][role="textbox"], div[contenteditable="true"]');
  return { logged: hasAvatar && !onAccounts, hasAvatar, hasSignIn,
           onAccounts, hasInput, url: location.href };
}
"""

SPEC = ProviderSpec(
    name='mistral', label='Mistral',
    url='https://chat.mistral.ai/chat', profile='.profile_mistral',
    sel_input=('div[contenteditable="true"][role="textbox"]', '[data-placeholder]', 'textarea[placeholder]', 'textarea'),
    response_selectors=('[data-message-role="assistant"]', '[class*="message-assistant"]', '[class*="assistant"]'),
    text_selectors=('[class*="markdown"]', '.markdown', '.prose'),
    code_selectors=('pre',),
    thinking_selectors=('[class*="thinking"]',),
    complete_mode='marker',
    experimental=True, status='experimental; validada so offline/fixture nesta fase',
    login_signal='avatar/settings/account/logout (inferido)',
    js_logged=JS_LOGGED,
)

MISTRAL_URL = SPEC.url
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
