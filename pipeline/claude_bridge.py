#!/usr/bin/env python3
"""claude_bridge.py — ponte fina para o chat web do Claude.

Toda a logica vive em bridge_base.py; aqui so o ProviderSpec.
Login honesto (sem hasInput); sem article generico; complete nao exige codigo.
Estado: experimental; validada so offline/fixture nesta fase. Seletores NAO validados contra site vivo
nesta fase (validacao offline: fixtures/fakes/DOM sintetico).
"""

from bridge_base import Bridge as _BaseBridge
from bridge_base import ProviderSpec, main_for, spec_js

JS_LOGGED = r"""
() => {
  const hasAvatar = !!document.querySelector('[data-testid*="avatar"], button[aria-label*="Account"], button[aria-label*="account"], img[alt*="Avatar"], a[href*="/settings"]');
  const hasSignIn = [...document.querySelectorAll('a, button')].some(e => {
    const t = ((e.innerText || '') + ' ' +
               (e.getAttribute('aria-label') || '')).trim().toLowerCase();
    return t === 'log in' || t === 'sign in' || t === 'entrar' || t === 'fazer login';
  });
  const onAccounts = /login|auth|accounts\.|signin|signup|oauth/.test(location.href.toLowerCase());
  const hasInput = !!document.querySelector('div[contenteditable="true"].ProseMirror, div[contenteditable="true"]');
  return { logged: hasAvatar && !onAccounts, hasAvatar, hasSignIn,
           onAccounts, hasInput, url: location.href };
}
"""

SPEC = ProviderSpec(
    name='claude', label='Claude',
    url='https://claude.ai/new', profile='.profile_claude',
    sel_input=('div[contenteditable="true"].ProseMirror', 'div.ProseMirror[contenteditable="true"]', 'div[contenteditable="true"][role="textbox"]'),
    response_selectors=('[class*="font-claude-message"]', '[data-is-streaming]', '[class*="assistant-message"]'),
    text_selectors=('.markdown', '[class*="markdown"]', '.prose'),
    code_selectors=('pre',),
    thinking_selectors=('[class*="thinking"]', '[data-thinking]'),
    complete_mode='marker',
    experimental=True, status='experimental; validada so offline/fixture nesta fase',
    login_signal='avatar/account/settings (inferido, nao validado ao vivo)',
    js_logged=JS_LOGGED,
)

CLAUDE_URL = SPEC.url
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
