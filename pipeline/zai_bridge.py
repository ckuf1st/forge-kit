#!/usr/bin/env python3
"""zai_bridge.py — ponte fina para o chat web do Z.ai.

Toda a logica vive em bridge_base.py; aqui so o ProviderSpec.
Regex de overlay ancorada (sem x solto); login honesto.
Estado: experimental; validada so offline/fixture nesta fase. Seletores NAO validados contra site vivo
nesta fase (validacao offline: fixtures/fakes/DOM sintetico).
"""

from bridge_base import Bridge as _BaseBridge
from bridge_base import ProviderSpec, main_for, spec_js

JS_LOGGED = r"""
() => {
  const hasAvatar = !!document.querySelector('[class*="avatar"], img[class*="avatar"], button[aria-label*="Account"], a[href*="logout"]');
  const hasSignIn = [...document.querySelectorAll('a, button')].some(e => {
    const t = ((e.innerText || '') + ' ' +
               (e.getAttribute('aria-label') || '')).trim().toLowerCase();
    return t === 'log in' || t === 'sign in' || t === 'entrar' || t === 'login' || t === 'sign up' || t === '登录' || t === '注册';
  });
  const onAccounts = /login|auth|accounts\.|signin|signup|oauth/.test(location.href.toLowerCase());
  const hasInput = !!document.querySelector('textarea, div[contenteditable="true"][role="textbox"], div[contenteditable="true"]');
  return { logged: hasAvatar && !onAccounts, hasAvatar, hasSignIn,
           onAccounts, hasInput, url: location.href };
}
"""

SPEC = ProviderSpec(
    name='zai', label='Z.ai',
    url='https://chat.z.ai/', profile='.profile_zai',
    sel_input=('div[contenteditable="true"][role="textbox"]', '[data-placeholder]', 'textarea[placeholder]', 'textarea'),
    response_selectors=('[data-message-role="assistant"]', '[class*="assistant-message"]', '[class*="assistant"]'),
    text_selectors=('[class*="markdown"]', '.markdown', '.prose'),
    code_selectors=('pre',),
    thinking_selectors=('[class*="thinking"]', '[class*="reasoning"]'),
    complete_mode='marker',
    pre_send_hook='zai_overlays',
    experimental=True, status='experimental; validada so offline/fixture nesta fase',
    login_signal='avatar/account/logout (inferido; sem [class*=user] generico)',
    js_logged=JS_LOGGED,
)

ZAI_URL = SPEC.url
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
