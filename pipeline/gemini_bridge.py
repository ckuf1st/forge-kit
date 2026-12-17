#!/usr/bin/env python3
"""gemini_bridge.py — ponte fina para o chat web do Gemini.

Toda a logica vive em bridge_base.py; aqui so o ProviderSpec.
Referencia do projeto; seletores especificos (model-response/code-block).
Estado: confiavel (uso longo); nesta fase validada so offline/fixture. Seletores NAO validados contra site vivo
nesta fase (validacao offline: fixtures/fakes/DOM sintetico).
"""

from bridge_base import Bridge as _BaseBridge
from bridge_base import ProviderSpec, main_for, spec_js

JS_LOGGED = r"""
() => {
  const hasAvatar = !!document.querySelector('a[href*="SignOutOptions"], a[aria-label*="Conta do Google"], a[aria-label*="Google Account"], img[alt*="Google Account"], img[alt*="Conta do Google"]');
  const hasSignIn = [...document.querySelectorAll('a, button')].some(e => {
    const t = ((e.innerText || '') + ' ' +
               (e.getAttribute('aria-label') || '')).trim().toLowerCase();
    return t === 'log in' || t === 'sign in' || t === 'entrar' || t === 'fazer login';
  });
  const onAccounts = location.hostname.includes('accounts.google.com');
  const hasInput = !!document.querySelector('div[contenteditable="true"][role="textbox"], rich-textarea div[contenteditable="true"]');
  return { logged: hasAvatar && !onAccounts, hasAvatar, hasSignIn,
           onAccounts, hasInput, url: location.href };
}
"""

SPEC = ProviderSpec(
    name='gemini', label='Gemini',
    url='https://gemini.google.com/app', profile='.profile',
    sel_input=('div[contenteditable="true"][role="textbox"]', 'rich-textarea div[contenteditable="true"]'),
    response_selectors=('model-response',),
    text_selectors=('message-content .markdown', '.markdown'),
    code_selectors=('code-block', 'pre'),
    thinking_selectors=('model-thoughts', '[class*="thought"]'),
    complete_mode='stable',
    streaming_selectors=('model-thoughts[aria-busy="true"]',),
    experimental=False, status='confiavel (uso longo); nesta fase validada so offline/fixture',
    login_signal='link SignOutOptions/avatar da conta Google',
    js_logged=JS_LOGGED,
)

GEMINI_URL = SPEC.url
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
