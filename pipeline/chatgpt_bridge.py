#!/usr/bin/env python3
"""chatgpt_bridge.py — ponte fina para o chat web do ChatGPT.

Toda a logica vive em bridge_base.py; aqui so o ProviderSpec.
Estado/extracao escopados ao ultimo turno assistant (antes: pagina inteira); settle minimo 8s.
Estado: experimental; validada so offline/fixture nesta fase. Seletores NAO validados contra site vivo
nesta fase (validacao offline: fixtures/fakes/DOM sintetico).
"""

from bridge_base import Bridge as _BaseBridge
from bridge_base import ProviderSpec, main_for, spec_js

JS_LOGGED = r"""
() => {
  const hasAvatar = !!document.querySelector('[data-testid="profile-button"], [data-testid="account-settings-button"], a[href*="/logout"], button[aria-label*="Conta"], button[aria-label*="Account"], button[aria-label*="Perfil"], button[aria-label*="Profile"]');
  const hasSignIn = [...document.querySelectorAll('a, button')].some(e => {
    const t = ((e.innerText || '') + ' ' +
               (e.getAttribute('aria-label') || '')).trim().toLowerCase();
    return t === 'log in' || t === 'sign in' || t === 'entrar' || t === 'fazer login';
  });
  const onAccounts = /auth0|accounts\.google\.com|login\.openai\.com/.test(location.hostname);
  const hasInput = !!document.querySelector('#prompt-textarea, textarea[data-id="root"], div[contenteditable="true"]');
  return { logged: hasAvatar && !onAccounts, hasAvatar, hasSignIn,
           onAccounts, hasInput, url: location.href };
}
"""

SPEC = ProviderSpec(
    name='chatgpt', label='ChatGPT',
    url='https://chatgpt.com/', profile='.profile_chatgpt',
    sel_input=('#prompt-textarea', 'div[contenteditable="true"][id="prompt-textarea"]', 'textarea[data-id="root"]', 'div[contenteditable="true"][role="textbox"]'),
    response_selectors=('[data-message-author-role="assistant"]',),
    text_selectors=('.markdown', '[class*="markdown"]'),
    code_selectors=('.cm-scroller', 'pre'),
    user_selectors=('[data-message-author-role="user"]',),
    thinking_selectors=('[class*="thinking"]',),
    complete_mode='stable',
    settle_min=8.0,
    pre_send_hook='chatgpt_clear',
    extract_mode='chatgpt_cm',
    challenge_markers=('cf-browser-verification',),
    experimental=True, status='experimental; validada so offline/fixture nesta fase',
    login_signal='[data-testid=profile-button]/account ou logout (sidebar nao basta mais)',
    js_logged=JS_LOGGED,
)

CHATGPT_URL = SPEC.url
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
