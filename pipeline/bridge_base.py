#!/usr/bin/env python3
"""bridge_base.py — base comum das 10 pontes web-chat (fase das pontes).

Premissa do projeto (confirmada pelo usuario): o chat direto no navegador
e o caminho principal de extracao de codigo, para nao ficar refem de API —
sem chave, sem cartao, sem quota. Nao ha gerador via API aqui.

Antes desta fase cada ``*_bridge.py`` era uma copia de ~700 linhas; corrigir
um bug exigia editar 10 arquivos e as correcoes nao propagavam. Agora a
classe ``Bridge`` inteira vive aqui e cada provider e apenas um
``ProviderSpec`` declarativo (URL, perfil, seletores ORDENADOS tentados em
sequencia, JS de login especifico, hook pre-envio). Os ``*_bridge.py``
finos mantem CLI, nomes de arquivo e os aliases ``JS_*``/``Bridge(args)``
para ``loop.py``/``forge.py``/testes nao quebrarem.

Contrato de economia: a resposta completa nunca vai para o stdout; vai
para arquivo e o stdout recebe so o relatorio compacto.

Exit codes (0-8 herdados das fases anteriores, 9-12 novos):
    0 ok | 2 login nao concluido | 3 sem resposta estavel (timeout)
    4 resposta vazia | 5 sem prompt | 6 CAPTCHA/desafio nao resolvido
    7 erro/rate-limit do provider | 8 zero blocos em --split
    9 seletor nao achado (composer/resposta) | 10 sessao expirada na espera
    11 envio nao confirmado (apos 1 retry seguro) | 12 erro inesperado

NENHUM seletor aqui foi validado contra site vivo nesta fase: a validacao
e offline (fixtures + fakes + DOM sintetico). Seletores inferidos estao
marcados ``experimental=True`` no spec e na documentacao.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

EXIT_OK = 0
EXIT_LOGIN = 2
EXIT_TIMEOUT = 3
EXIT_EMPTY = 4
EXIT_NO_PROMPT = 5
EXIT_CAPTCHA = 6
EXIT_PROVIDER_ERROR = 7
EXIT_NO_CODE_BLOCKS = 8
EXIT_SELECTOR_NOT_FOUND = 9
EXIT_SESSION_EXPIRED = 10
EXIT_SEND_NOT_CONFIRMED = 11
EXIT_BRIDGE_ERROR = 12


class SelectorNotFound(RuntimeError):
    """Nenhum seletor ordenado do composer casou (exit 9)."""


class SendNotConfirmed(RuntimeError):
    """Envio nao confirmado mesmo apos o retry unico seguro (exit 11)."""


# --------------------------------------------------------------------- spec

@dataclass(frozen=True)
class ProviderSpec:
    """Descricao declarativa de uma ponte. So dados, sem logica."""

    name: str                       # ex.: "gemini"
    label: str                      # ex.: "Gemini"
    url: str                        # URL de chat novo / home
    profile: str                    # perfil persistente default
    sel_input: tuple[str, ...]      # composer: tentados EM ORDEM
    response_selectors: tuple[str, ...]   # turno do assistente, em ordem
    js_logged: str                  # sinal positivo especifico de login
    text_selectors: tuple[str, ...] = ()
    code_selectors: tuple[str, ...] = ("pre",)
    thinking_selectors: tuple[str, ...] = ()
    # data-message-author-role e atributo do ChatGPT: so ele o declara.
    user_selectors: tuple[str, ...] = (
        '[data-role="user"]', '[class*="user-message"]',
        '[data-message-role="user"]',
    )
    response_requires: str = ""     # descendente exigido (ex.: markdown)
    footer_pattern: str = ""        # regex JS de rodape (complete=footer)
    complete_mode: str = "marker"   # stable | marker | footer
    settle_min: float = 0.0         # piso de settle (ChatGPT: 8s)
    pre_send_hook: str = ""         # qwen_coder | zai_overlays | chatgpt_clear
    js_send: str = ""               # vazio = JS_SEND padrao
    challenge_markers: tuple[str, ...] = ()
    streaming_selectors: tuple[str, ...] = ()
    normalize_text: bool = False    # Qwen: NBSP/zero-width, rotulo, numeros
    extract_mode: str = "generic"   # generic | chatgpt_cm
    experimental: bool = True       # seletores nao validados ao vivo
    status: str = "experimental"    # texto honesto p/ doc/dry-run
    login_signal: str = ""          # descricao do sinal positivo


# ------------------------------------------------- baseline / classificacao
# (absorvido do bridge_common.py do A3; aquele modulo virou re-export)

_ERROR_PATTERNS = (
    r"rate[ -]?limit", r"too many requests", r"usage limit",
    r"message limit", r"quota (exceeded|reached)",
    r"you'?ve reached (your|the) (limit|maximum)",
    r"try again (later|in \d+)", r"something went wrong",
    r"error (generating|loading) (the )?response", r"failed to generate",
    r"network error", r"limite de (uso|mensagens|requisi)",
    r"muitas solicita", r"tente novamente (mais tarde|em \d+)",
    r"algo deu errado", r"erro ao gerar",
    r"servi[cç]o indispon[ií]vel", r"service unavailable",
)
_RE_PROVIDER_ERROR = re.compile("|".join(_ERROR_PATTERNS), re.IGNORECASE)
_RE_RATE_LIMIT = re.compile(
    r"rate[ -]?limit|too many requests|usage limit|message limit|"
    r"quota|limite de (uso|mensagens)|muitas solicita|"
    r"you'?ve reached (your|the) (limit|maximum)", re.IGNORECASE)
_MAX_ERROR_TEXT_CHARS = 1000


def capture_baseline(page, js_state: str) -> dict | None:
    """Fotografa a conversa ANTES do envio (anti resposta-antiga, A3).

    Retorna None se a leitura falhar; ``state_changed`` cai entao no
    comportamento legado em vez de travar a ponte.
    """
    try:
        st = page.evaluate(js_state)
    except Exception:
        return None
    if not isinstance(st, dict):
        return None
    return {
        "count": int(st.get("count") or 0),
        "length": int(st.get("length") or 0),
        "footers": int(st.get("footers") or 0),
        "streaming": bool(st.get("streaming")),
        "error_text": st.get("error_text") or "",
    }


def state_changed(baseline: dict | None, state: dict,
                  saw_streaming: bool = False) -> bool:
    """True somente se ``state`` prova resposta nova vs. o baseline."""
    count = int(state.get("count") or 0)
    length = int(state.get("length") or 0)
    if baseline is None:
        return count > 0
    if saw_streaming and not baseline.get("streaming"):
        return count > 0 or length > 0
    if count > baseline["count"]:
        return True
    if int(state.get("footers") or 0) > baseline.get("footers", 0):
        return True
    return count > 0 and count == baseline["count"] and length != baseline["length"]


def detect_provider_error(text: str) -> bool:
    """True se o texto curto capturado parece banner de erro/rate-limit."""
    clean = (text or "").strip()
    if not clean or len(clean) > _MAX_ERROR_TEXT_CHARS:
        return False
    return bool(_RE_PROVIDER_ERROR.search(clean))


def classify_response(text: str, usable_files: int,
                      split: bool) -> tuple[str | None, int]:
    """(warning, exit_code) da resposta capturada. Ver A3."""
    if usable_files > 0:
        return None, EXIT_OK
    if detect_provider_error(text):
        return "provider_error_or_rate_limit", EXIT_PROVIDER_ERROR
    if split:
        return "no_code_blocks", EXIT_NO_CODE_BLOCKS
    return None, EXIT_OK


def error_kind(text: str) -> str | None:
    """'rate_limit' | 'provider_error' | None para texto de banner."""
    if not detect_provider_error(text):
        return None
    return "rate_limit" if _RE_RATE_LIMIT.search(text or "") else "provider_error"


# ---------------------------------------------------------------- arquivos

CODE_EXTS = (
    "py|js|mjs|cjs|ts|tsx|jsx|json|html|htm|css|scss|sh|ps1|bat|sql|yml|yaml|"
    "toml|ini|cfg|md|txt|java|kt|go|rs|c|h|cpp|hpp|cs|rb|php|swift|lua|r|dart"
)
RE_NAME_COMMENT = re.compile(
    rf"^\s*(?:#|//|--|;|/\*+|\*)\s*([A-Za-z0-9_./\\-]+\.(?:{CODE_EXTS}))\s*(?:\*/)?\s*$")
RE_NAME_HEADING = re.compile(
    rf"^\s*#{{1,6}}\s+`?([A-Za-z0-9_./\\-]+\.(?:{CODE_EXTS}))`?\s*$")
RE_NAME_BACKTICK = re.compile(rf"`([A-Za-z0-9_./\\-]+\.(?:{CODE_EXTS}))`")
RE_FENCE = re.compile(r"```([A-Za-z0-9_+-]*)\s*\n(.*?)```", re.S)
RE_BARE_FILENAME = re.compile(rf"^\s*([A-Za-z0-9_./\\-]+\.(?:{CODE_EXTS}))\s*$")


def sanitize_name(name: str) -> str | None:
    """Impede path traversal e caminhos absolutos vindos do modelo."""
    name = name.strip().strip("`").replace("\\", "/")
    if not name or name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        return None
    if ".." in name.split("/"):
        return None
    parts = [p for p in name.split("/") if p not in ("", ".")]
    if not parts or len(parts) > 4:
        return None
    return "/".join(parts)


def guess_filename(block_text: str, lang: str, index: int) -> str:
    """Descobre o nome do arquivo pelo proprio bloco, ou gera um generico."""
    lines = [ln for ln in block_text.splitlines() if ln.strip()][:10]
    for ln in lines:
        for rx in (RE_NAME_COMMENT, RE_NAME_HEADING, RE_NAME_BACKTICK,
                   RE_BARE_FILENAME):
            m = rx.match(ln)
            if m:
                safe = sanitize_name(m.group(1))
                if safe:
                    return safe
    ext = {
        "python": "py", "py": "py", "javascript": "js", "js": "js",
        "typescript": "ts", "ts": "ts", "bash": "sh", "shell": "sh",
        "powershell": "ps1", "html": "html", "css": "css", "json": "json",
        "sql": "sql", "yaml": "yml", "yml": "yml", "markdown": "md",
        "md": "md",
    }.get((lang or "").lower(), "txt")
    return f"block_{index + 1:02d}.{ext}"


def write_unique(out_dir: Path, rel: str, content: str,
                 overwrite: bool = False) -> Path:
    """Grava o arquivo; colisao ganha sufixo _2, _3... salvo overwrite."""
    target = out_dir / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not overwrite:
        stem, suffix = target.stem, target.suffix
        n = 2
        while True:
            cand = target.with_name(f"{stem}_{n}{suffix}")
            if not cand.exists():
                target = cand
                break
            n += 1
    target.write_text(content, encoding="utf-8")
    return target


# ---------------------------------------------------------------- JS comum
# Os JS de estado/extracao sao GERADOS a partir do spec: seletores em ordem
# (primeiro que casa vence; nada de uniao CSS resolvida por ordem do DOM),
# resposta escopada ao ULTIMO turno do assistente, mensagem do usuario e
# bloco de thinking excluidos do texto/comprimento.

_JS_ERROR_RE = (
    r"/rate[ -]?limit|too many requests|usage limit|message limit|"
    r"quota (exceeded|reached)|you'?ve reached (your|the) (limit|maximum)|"
    r"try again (later|in \d+)|something went wrong|failed to generate|"
    r"network error|limite de (uso|mensagens)|muitas solicita|"
    r"tente novamente (mais tarde|em \d+)|algo deu errado|erro ao gerar|"
    r"service unavailable/i"
)
_JS_RATE_RE = (
    r"/rate[ -]?limit|too many requests|usage limit|message limit|quota|"
    r"limite de (uso|mensagens)|muitas solicita|"
    r"you'?ve reached (your|the) (limit|maximum)/i"
)


def _js_list(values: tuple[str, ...]) -> str:
    return json.dumps(list(values), ensure_ascii=False)


def _fill(template: str, *values: str) -> str:
    """Substitui %s em sequencia (templates JS tem muitas chaves p/ format)."""
    for value in values:
        template = template.replace("%s", value, 1)
    return template


def _js_helpers(spec: ProviderSpec) -> str:
    return _fill("""
  const RESP_SELS = %s;
  const USER_SELS = %s;
  const THINK_SELS = %s;
  const REQUIRES = %s;
  const txtOf = e => ((e && (e.innerText || e.textContent)) || '');
  function isUser(e) {
    return USER_SELS.some(s => { try { return e.matches(s) || !!e.closest(s); }
                                 catch (_) { return false; } });
  }
  function assistantNodes() {
    for (const sel of RESP_SELS) {
      let nodes = [];
      try { nodes = [...document.querySelectorAll(sel)]; } catch (_) { continue; }
      nodes = nodes.filter(e => !isUser(e) && txtOf(e).trim().length > 0);
      if (REQUIRES) nodes = nodes.filter(e => e.querySelector(REQUIRES));
      // aninhados: fica so o mais externo de cada turno
      nodes = nodes.filter(e => !nodes.some(o => o !== e && o.contains(e)));
      if (nodes.length) return nodes;
    }
    return [];
  }
  function cleanClone(node) {
    const clone = node.cloneNode(true);
    for (const sel of [...THINK_SELS, ...USER_SELS]) {
      try { clone.querySelectorAll(sel).forEach(e => e.remove()); }
      catch (_) {}
    }
    return clone;
  }
  function stopVisible() {
    return [...document.querySelectorAll('button, [role="button"]')].some(b => {
      const l = ((b.getAttribute('aria-label') || '') + ' ' +
                 txtOf(b)).toLowerCase();
      return (l.includes('stop') || l.includes('parar') ||
              l.includes('interrupt') || l.includes('\\u505c\\u6b62')) &&
             !b.disabled && b.offsetParent !== null;
    });
  }
  function errorBanner(last) {
    const cands = [...document.querySelectorAll(
      '[role="alert"], [class*="error"], [class*="toast"], [class*="banner"]')];
    if (last && txtOf(last).trim().length <= 1000) cands.push(last);
    for (const e of cands) {
      const t = txtOf(e).trim();
      if (t && t.length <= 1000 && %s.test(t)) {
        return { kind: %s.test(t) ? 'rate_limit' : 'provider_error',
                 text: t.slice(0, 300) };
      }
    }
    return null;
  }
""", _js_list(spec.response_selectors), _js_list(spec.user_selectors),
       _js_list(spec.thinking_selectors), json.dumps(spec.response_requires),
       _JS_ERROR_RE, _JS_RATE_RE)


def build_js_state(spec: ProviderSpec) -> str:
    footer = ("(document.body.innerText.match(/" + spec.footer_pattern
              + "/gi) || []).length") if spec.footer_pattern else "0"
    streaming_extra = " || ".join(
        "!!document.querySelector(" + json.dumps(s) + ")"
        for s in spec.streaming_selectors) or "false"
    return _fill("""
() => {
%s
  const nodes = assistantNodes();
  const last = nodes[nodes.length - 1] || null;
  const clean = last ? cleanClone(last) : null;
  const length = clean ? txtOf(clean).length : 0;
  const footers = %s;
  const streaming = stopVisible() || (%s);
  // thinking: ocupado (aria-busy) ou ainda sem resposta fora dele.
  let thinking = false;
  if (last) {
    for (const sel of THINK_SELS) {
      let els = [];
      try { els = [...last.querySelectorAll(sel)]; } catch (_) {}
      if (els.some(e => e.getAttribute('aria-busy') === 'true' ||
                        e.getAttribute('data-streaming') === 'true' ||
                        (txtOf(e).trim() && length === 0))) thinking = true;
    }
  }
  const hasActions = !!(last && last.querySelector(
    '[aria-label*="Copy" i], [aria-label*="Copiar" i], ' +
    '[aria-label*="Regenerate" i], [aria-label*="feedback" i], ' +
    'button[data-testid*="copy"], button[data-testid*="regenerate"]'));
  let complete = false;
  if (!streaming && !thinking && length > 0) {
    complete = %s;
  }
  const err = errorBanner(last);
  return { count: nodes.length, length, streaming, thinking, complete,
           footers, has_actions: hasActions,
           error_kind: err ? err.kind : null,
           error_text: err ? err.text : '' };
}
""", _js_helpers(spec), footer, streaming_extra,
       {"footer": "nodes.length > 0 && footers >= nodes.length",
        "marker": "hasActions",
        "stable": "true"}[spec.complete_mode])


def build_js_extract(spec: ProviderSpec) -> str:
    normalize = "true" if spec.normalize_text else "false"
    if spec.extract_mode == "chatgpt_cm":
        body = """
  // CodeMirror virtualiza linhas: rola cada bloco DO ULTIMO TURNO apenas
  // (antes era a pagina inteira, incluindo respostas antigas).
  async function fullCode(el) {
    const before = el.scrollTop;
    el.scrollTop = 0;
    const lines = [];
    let last = null;
    for (let i = 0; i < 400; i++) {
      const text = txtOf(el);
      if (text !== last) {
        for (const ln of text.split('\\n')) {
          if (lines.length && lines[lines.length - 1] === ln) continue;
          lines.push(ln);
        }
        last = text;
      }
      if (el.scrollTop + el.clientHeight >= el.scrollHeight - 2) break;
      el.scrollTop += Math.max(1, Math.floor(el.clientHeight / 2));
      await new Promise(r => setTimeout(r, 50));
    }
    el.scrollTop = before;
    return lines.join('\\n').trim();
  }
  const hosts = [...last.querySelectorAll('.cm-scroller')]
    .filter(el => txtOf(el).trim());
  const blocks = [];
  for (const el of hosts) {
    const lm = String(el.className || '').match(/language-([\\w+-]+)/);
    blocks.push({ index: blocks.length, lang: lm ? lm[1] : '',
                  code: await fullCode(el) });
  }
  const text = txtOf(cleanClone(last)).trim() ||
               blocks.map(b => b.code).join('\\n\\n');
  return { text, blocks, url: location.href };
"""
        return _fill(
            "\nasync () => {\n%s\n  const nodes = assistantNodes();\n"
            "  const last = nodes[nodes.length - 1];\n"
            "  if (!last) return null;\n%s\n}\n", _js_helpers(spec), body)
    return _fill("""
() => {
%s
  const CODE_SELS = %s;
  const TEXT_SELS = %s;
  const NORMALIZE = %s;
  const nodes = assistantNodes();
  const last = nodes[nodes.length - 1];
  if (!last) return null;
  const clean = cleanClone(last);
  let hosts = [];
  for (const sel of CODE_SELS) {
    hosts = [...clean.querySelectorAll(sel)];
    if (hosts.length) break;
  }
  const norm = s => NORMALIZE
    ? (s || '').replace(/\\u00a0/g, ' ').replace(/[\\u200b-\\u200d\\ufeff]/g, '')
    : (s || '');
  const blocks = hosts.map((el, i) => {
    const codeEl = el.querySelector('.qwen-markdown-code-body, code') || el;
    const lm = String(codeEl.className || '').match(/language-([\\w+-]+)/);
    const head = el.querySelector(
      '.code-block-decoration, .code-block-header, .ds-code-header, ' +
      '[class*="language"], [class*="header"]');
    let lang = lm ? lm[1] : (head ? txtOf(head).trim().split('\\n')[0] : '');
    lang = lang.replace(/^(copy|code|edit|run)\\s*/i, '').trim();
    let code = norm(txtOf(codeEl));
    if (NORMALIZE) {
      // Qwen poe rotulo da linguagem e numeros de linha dentro do <pre>.
      const raw = code.split('\\n');
      if (raw.length && /^[A-Za-z+#][\\w+#-]{0,20}$/.test((raw[0] || '').trim())) {
        lang = lang || raw.shift().trim();
      }
      code = raw.filter(ln => !/^\\d+$/.test((ln || '').trim()))
                .join('\\n').trim();
    }
    return { index: i, lang, code };
  });
  let textEl = null;
  for (const sel of TEXT_SELS) {
    textEl = clean.querySelector(sel);
    if (textEl) break;
  }
  return { text: norm(txtOf(textEl || clean)), blocks, url: location.href };
}
""", _js_helpers(spec), _js_list(spec.code_selectors),
       _js_list(spec.text_selectors), normalize)


JS_CONTINUE = r"""
() => {
  const els = [...document.querySelectorAll('button, [role="button"], a')];
  const wanted = /^(continue generating|continuar gerando|continue|continuar)$/i;
  const b = els.find(e => {
    const label = ((e.getAttribute('aria-label') || (e.innerText || '')) || '').trim();
    return wanted.test(label) && !e.disabled && e.offsetParent !== null;
  });
  if (b) { b.click(); return true; }
  return false;
}
"""

JS_SEND = r"""
() => {
  const direct = document.querySelector(
    'button[data-testid="send-button"]:not([disabled]), ' +
    'button[data-testid*="send"]:not([disabled])');
  if (direct && direct.offsetParent !== null) { direct.click(); return true; }
  const all = [...document.querySelectorAll('button, [role="button"]')];
  const bad = /upload|attach|anex|arquivo|file|image|photo|foto|microphone|mic|voz|voice/;
  const b = all.find(e => {
    const l = ((e.getAttribute('aria-label') || '') + ' ' +
               (e.getAttribute('data-testid') || '')).toLowerCase();
    const hit = l.includes('send message') || l.includes('enviar mensagem') ||
                l.includes('submit') || ((l.includes('send') || l.includes('enviar')) && !bad.test(l));
    return hit && !e.disabled && e.offsetParent !== null;
  });
  if (b) { b.click(); return true; }
  return false;
}
"""

# Hook Qwen: item "Coder" da sidebar (so em chat novo; em resume clicar
# pode navegar para fora da conversa retomada).
JS_CODER = r"""
() => {
  const e = [...document.querySelectorAll('a, button, div, [role="button"]')]
    .find(x => (x.innerText || '').trim() === 'Coder' ||
               (x.getAttribute('aria-label') || '').trim() === 'Coder');
  if (e) { e.click(); return true; }
  return false;
}
"""

# Hook Z.ai: fecha overlays/onboarding. Regex ANCORADA: o 'x' solto da
# versao antiga casava com qualquer botao contendo a letra x ("Next"...).
JS_DISMISS_OVERLAYS = r"""
() => {
  const wanted = /^(close|fechar|got it|entendi|skip|pular|dismiss|×|✕|x)$/i;
  const btn = [...document.querySelectorAll('button, [role="button"]')].find(b => {
    const t = ((b.innerText || '').trim() || (b.getAttribute('aria-label') || '').trim());
    const label = (b.getAttribute('aria-label') || '').toLowerCase();
    return (wanted.test(t) || label === 'close' || label === 'fechar') &&
           b.offsetParent !== null;
  });
  if (btn) { btn.click(); return true; }
  return false;
}
"""

_JS_CHALLENGE_MARKERS = (
    "verifique se você é humano", "verify you are human", "unusual traffic",
    "tráfego incomum", "desafio de segurança", "security check",
    "are you a robot", "just a moment", "enable javascript and cookies",
)


def build_js_challenge(spec: ProviderSpec) -> str:
    """Desafio anti-bot: detecta, nunca tenta resolver.

    Escopado a iframe/dialog/alerta ou pagina curta de desafio — nao varre
    o texto inteiro da conversa (uma spec sobre CAPTCHA disparava a espera
    de 180s na versao antiga).
    """
    markers = list(_JS_CHALLENGE_MARKERS) + list(spec.challenge_markers)
    return _fill("""
() => {
  const markers = %s;
  const frame = !!document.querySelector(
    'iframe[src*="recaptcha"], iframe[title*="captcha" i], ' +
    'iframe[src*="challenge"], iframe[src*="turnstile"], ' +
    'iframe[src*="hcaptcha"], iframe[src*="arkose"]');
  const scoped = [...document.querySelectorAll(
    '[role="dialog"], [role="alertdialog"], [role="alert"]')]
    .map(e => (e.innerText || '').toLowerCase()).join(' ');
  const title = (document.title || '').toLowerCase();
  const body = (document.body.innerText || '').toLowerCase();
  const hay = scoped + ' ' + title + (body.length < 2000 ? ' ' + body : '');
  const hit = markers.find(m => hay.includes(m)) || null;
  return { challenge: !!hit || frame, reason: hit || (frame ? 'iframe' : null) };
}
""", _js_list(tuple(markers)))


def build_js_composer(spec: ProviderSpec) -> str:
    """Estado do composer (seletores em ordem) p/ confirmar o envio."""
    return _fill("""
() => {
  for (const sel of %s) {
    let el = null;
    try { el = document.querySelector(sel); } catch (_) { continue; }
    if (el) {
      const v = (el.value !== undefined && el.value !== null)
        ? String(el.value) : (el.innerText || el.textContent || '');
      return { found: true, selector: sel, length: v.trim().length };
    }
  }
  return { found: false, selector: null, length: 0 };
}
""", _js_list(spec.sel_input))


# Diagnostico: esqueleto do DOM (tags/classes/ids), sem texto da conversa.
JS_DIAG = r"""
() => {
  const els = [...document.querySelectorAll(
    'button, a, textarea, input, [contenteditable], [role], ' +
    '[class*="message"], [class*="avatar"], [data-testid]')].slice(0, 120);
  return {
    url: location.href, title: document.title,
    elements: els.map(e => ({
      tag: e.tagName.toLowerCase(),
      id: e.id || '', cls: String(e.className || '').slice(0, 80),
      testid: e.getAttribute('data-testid') || '',
      role: e.getAttribute('role') || '',
      label: (e.getAttribute('aria-label') || '').slice(0, 60),
    })),
  };
}
"""


@cache
def spec_js(spec: ProviderSpec) -> dict[str, str]:
    """Todos os JS de um spec, gerados uma vez (aliases JS_* dos modulos)."""
    return {
        "JS_STATE": build_js_state(spec),
        "JS_EXTRACT": build_js_extract(spec),
        "JS_CHALLENGE": build_js_challenge(spec),
        "JS_CONTINUE": JS_CONTINUE,
        "JS_SEND": spec.js_send or JS_SEND,
        "JS_LOGGED": spec.js_logged,
        "JS_COMPOSER": build_js_composer(spec),
    }


# ------------------------------------------------------------------- ponte

class Bridge:
    """Ponte generica dirigida por ProviderSpec (ver docstring do modulo)."""

    def __init__(self, spec: ProviderSpec, args):
        self.spec = spec
        self.args = args
        self.js = spec_js(spec)
        self.profile = Path(
            getattr(args, "profile", None) or spec.profile).expanduser().resolve()
        self.out_dir = Path(
            getattr(args, "out_dir", None) or "out").expanduser().resolve()
        self._baseline: dict | None = None
        self._diagnostics: list[str] = []

    # -- atalhos de args com default (testes usam SimpleNamespace parcial)
    def _arg(self, name, default):
        value = getattr(self.args, name, default)
        return default if value is None else value

    def _launch(self, pw):
        self.profile.mkdir(parents=True, exist_ok=True)
        common = dict(
            user_data_dir=str(self.profile),
            headless=bool(self._arg("headless", False)),
            args=["--disable-blink-features=AutomationControlled",
                  "--start-maximized"],
            no_viewport=True,
        )
        # Chrome real preserva a sessao de forma mais estavel que o Chromium.
        try:
            ctx = pw.chromium.launch_persistent_context(channel="chrome", **common)
        except Exception:
            print("AVISO: Chrome nao disponivel; usando Chromium do "
                  "Playwright (a sessao pode nao persistir igual).",
                  file=sys.stderr, flush=True)
            ctx = pw.chromium.launch_persistent_context(**common)
        ctx.set_default_timeout(int(self._arg("timeout", 300)) * 1000)
        return ctx

    # ------------------------------------------------------------- estados
    def _eval(self, page, key, default=None):
        try:
            return page.evaluate(self.js[key])
        except Exception:
            return default

    def _challenge_state(self, page) -> dict:
        st = self._eval(page, "JS_CHALLENGE", {"challenge": False, "reason": None})
        return st if isinstance(st, dict) else {"challenge": False, "reason": None}

    def _logged_state(self, page) -> dict:
        st = self._eval(page, "JS_LOGGED")
        if not isinstance(st, dict):
            return {"logged": False, "hasAvatar": False, "hasSignIn": True,
                    "onAccounts": False, "hasInput": False, "valid": False}
        # Login honesto: sinal positivo especifico (hasAvatar/logged).
        # hasInput NUNCA basta (composer aparece deslogado) e hasSignIn
        # sozinho nao veta quando o sinal positivo esta presente (Qwen
        # mostra "Fazer login" mesmo logado).
        logged = bool(st.get("logged", st.get("hasAvatar")))
        return {**st, "valid": True,
                "logged": logged and not st.get("onAccounts")}

    def _is_ready(self, st: dict) -> bool:
        return bool(st.get("logged") and st.get("hasInput")
                    and not st.get("onAccounts"))

    def _diagnose(self, page, reason: str, state: dict | None = None) -> str:
        """Salva diagnostico de falha: JSON (estado+esqueleto DOM) + screenshot.

        Sem texto da conversa: so estrutura (tag/classe/id/label), estado
        JS e URL. Retorna o caminho do JSON (ou '' se nao deu para gravar).
        """
        try:
            diag_dir = self.out_dir / "diagnostics"
            diag_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base = diag_dir / f"{self.spec.name}_{reason}_{stamp}"
            payload = {
                "provider": self.spec.name, "reason": reason,
                "timestamp": stamp, "url": getattr(page, "url", ""),
                "state": state or {},
                "logged": self._logged_state(page),
                "challenge": self._challenge_state(page),
                "dom": None,
            }
            try:
                payload["dom"] = page.evaluate(JS_DIAG)
            except Exception:
                payload["dom"] = None
            shot = base.with_suffix(".png")
            with contextlib.suppress(Exception):
                page.screenshot(path=str(shot))
                if shot.is_file():
                    payload["screenshot"] = str(shot)
            path = base.with_suffix(".json")
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                            encoding="utf-8")
            self._diagnostics.append(str(path))
            print(f"  diagnostico: {path}", flush=True)
            return str(path)
        except Exception:
            return ""

    # ------------------------------------------------------- login/captcha
    def _target_url(self) -> str:
        return self._arg("chat_url", None) or self.spec.url

    def _renavigate(self, page, url: str) -> None:
        """Volta para a conversa alvo apos login/CAPTCHA manual."""
        if getattr(page, "url", "") != url:
            with contextlib.suppress(Exception):
                page.goto(url, wait_until="domcontentloaded")
                page.wait_for_timeout(800)

    def _wait_challenge(self, ctx, page) -> bool:
        print("DESAFIO/CAPTCHA detectado. Resolva na janela do navegador; "
              "aguardando sem reenviar o prompt.", flush=True)
        shot = self.profile.parent / f"captcha_{self.spec.name}.png"
        with contextlib.suppress(Exception):
            page.screenshot(path=str(shot))
            print(f"  captura: {shot}", flush=True)
        deadline = time.time() + float(self._arg("captcha_timeout", 180))
        while time.time() < deadline:
            for candidate in [page] + [p for p in ctx.pages if p is not page]:
                if (not self._challenge_state(candidate)["challenge"]
                        and self._is_ready(self._logged_state(candidate))):
                    print("  desafio resolvido.", flush=True)
                    return True
            page.wait_for_timeout(1000)
        print("TIMEOUT esperando resolucao do desafio.", flush=True)
        return False

    def _ensure_clear(self, ctx, page, renavigate_to: str | None = None) -> bool:
        if not self._challenge_state(page)["challenge"]:
            return True
        if not self._wait_challenge(ctx, page):
            return False
        if renavigate_to:
            self._renavigate(page, renavigate_to)
        return True

    def _ensure_logged(self, page) -> bool:
        """Confirma sessao pelo sinal positivo, nao pela caixa de texto."""
        page.goto(self._target_url(), wait_until="domcontentloaded")
        deadline = time.time() + float(self._arg("login_grace", 20))
        signed_out_polls = 0
        while time.time() < deadline:
            st = self._logged_state(page)
            if self._is_ready(st):
                return True
            if st.get("onAccounts") or (st.get("hasSignIn")
                                         and not st.get("logged")):
                signed_out_polls += 1
                if signed_out_polls >= 3:   # pagina assentou deslogada
                    return False
            else:
                signed_out_polls = 0
            page.wait_for_timeout(500)
        return False

    def _wait_login(self, ctx, page) -> bool:
        print(f"LOGIN ({self.spec.label}): faca o login na janela do "
              "navegador que abriu. Detectarei automaticamente "
              "(sem precisar apertar Enter).", flush=True)
        deadline = time.time() + float(self._arg("login_timeout", 300))
        while time.time() < deadline:
            for candidate in [page] + [p for p in ctx.pages if p is not page]:
                if self._is_ready(self._logged_state(candidate)):
                    print("LOGIN detectado.", flush=True)
                    return True
            try:
                page.wait_for_timeout(1000)
            except Exception:
                print("ERRO: janela do navegador fechou durante o login.",
                      file=sys.stderr, flush=True)
                return False
        print("TIMEOUT esperando login.", flush=True)
        return False

    # ------------------------------------------------------------ envio
    def _new_chat(self, page) -> None:
        page.goto(self.spec.url, wait_until="domcontentloaded")
        page.wait_for_timeout(800)
        clicked = self._eval(page, "JS_NEW_CHAT", False) \
            if "JS_NEW_CHAT" in self.js else page.evaluate(_JS_NEW_CHAT)
        if clicked:
            page.wait_for_timeout(800)

    def _dismiss_overlays(self, page) -> None:
        for _ in range(3):
            try:
                closed = page.evaluate(JS_DISMISS_OVERLAYS)
            except Exception:
                closed = False
            if not closed:
                break
            page.wait_for_timeout(400)
        with contextlib.suppress(Exception):
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)

    def _find_input(self, page):
        """Composer pelos seletores ORDENADOS: primeiro que aparece vence."""
        selectors = self.spec.sel_input
        for i, sel in enumerate(selectors):
            timeout = 10000 if i == len(selectors) - 1 else 1500
            try:
                page.wait_for_selector(sel, timeout=timeout)
            except Exception:
                continue
            box = page.locator(sel).first
            count = box.count() if hasattr(box, "count") else 1
            if count:
                return box, sel
        raise SelectorNotFound(
            f"composer nao achado ({self.spec.name}): {list(selectors)}")

    def _composer_state(self, page) -> dict:
        st = self._eval(page, "JS_COMPOSER")
        return st if isinstance(st, dict) else {"found": False, "length": 0}

    def _response_started(self, page) -> bool:
        st = self._eval(page, "JS_STATE")
        if not isinstance(st, dict):
            return False
        return bool(st.get("streaming")) or state_changed(
            self._baseline, st, bool(st.get("streaming")))

    def _confirm_sent(self, page, tries: int = 8) -> bool:
        """Envio confirmado = composer esvaziou OU resposta comecou."""
        for _ in range(tries):
            if self._response_started(page):
                return True
            comp = self._composer_state(page)
            if comp.get("found") and int(comp.get("length") or 0) == 0:
                return True
            page.wait_for_timeout(400)
        return self._response_started(page)

    def _click_send(self, page, box) -> None:
        if not self._eval(page, "JS_SEND", False):
            box.click()
            page.keyboard.press("Enter")
        page.wait_for_timeout(600)

    def _send(self, page, text: str) -> None:
        hook = self.spec.pre_send_hook
        if hook == "zai_overlays":
            self._dismiss_overlays(page)
        box, _sel = self._find_input(page)
        try:
            box.click(timeout=5000)
        except Exception:
            if hook == "zai_overlays":
                self._dismiss_overlays(page)
            box.click(timeout=10000)
        page.wait_for_timeout(200)
        if hook == "chatgpt_clear":
            # O compositor do ChatGPT guarda texto entre paginas: limpa antes.
            page.keyboard.press("Control+A")
            page.keyboard.press("Backspace")
            page.wait_for_timeout(150)
        page.keyboard.insert_text(text)
        page.wait_for_timeout(500)
        comp = self._composer_state(page)
        if comp.get("found") and int(comp.get("length") or 0) == 0:
            # insert nao pegou: reinsere uma vez antes de qualquer envio.
            page.keyboard.insert_text(text)
            page.wait_for_timeout(500)

        self._click_send(page, box)
        if self._confirm_sent(page):
            return
        # Retry UNICO e seguro: so se nenhuma resposta comecou e o texto
        # continua no composer (re-clica enviar; nunca reinsere o prompt,
        # nunca reenvia apos resposta iniciada).
        if self._response_started(page):
            return
        time.sleep(float(self._arg("send_retry_backoff", 1.0)))
        comp = self._composer_state(page)
        if comp.get("found") and int(comp.get("length") or 0) > 0:
            self._click_send(page, box)
            if self._confirm_sent(page):
                return
        if self._response_started(page):
            return
        raise SendNotConfirmed(
            f"envio nao confirmado ({self.spec.name}): composer nao "
            "esvaziou e nenhuma resposta comecou apos 1 retry")

    # ------------------------------------------------------------- espera
    def _wait_done(self, page) -> dict:
        settle = max(float(self._arg("settle", 3.0)), self.spec.settle_min)
        deadline = time.time() + float(self._arg("timeout", 300))
        poll = float(self._arg("poll_interval", 0.4))
        last_len = -1
        stable_since = None
        started = False
        continues = 0
        last_st: dict = {}
        baseline = getattr(self, "_baseline", None)
        saw_streaming = False
        changed = False
        error_polls = 0
        expired_polls = 0
        poll_no = 0

        while time.time() < deadline:
            poll_no += 1
            st = page.evaluate(self.js["JS_STATE"])
            if not isinstance(st, dict):
                st = {"count": 0, "length": 0, "streaming": False}
            last_st = st
            if st.get("streaming") or st.get("thinking"):
                saw_streaming = True

            # Erro/rate-limit DURANTE a espera: banner novo (diferente do
            # baseline) confirmado em 2 polls seguidos.
            err_kind = st.get("error_kind")
            err_text = st.get("error_text") or ""
            if err_kind and err_text != (baseline or {}).get("error_text", ""):
                error_polls += 1
                if error_polls >= 2:
                    return {"ok": False, "length": st.get("length", 0),
                            "reason": err_kind, "continues": continues,
                            "exit_code": EXIT_PROVIDER_ERROR,
                            "warning": f"provider_{err_kind}_during_wait",
                            "state": st}
            else:
                error_polls = 0

            # Sessao expirada durante a espera (checagem periodica).
            if poll_no % 5 == 0:
                logged = self._logged_state(page)
                if logged.get("valid") and (logged.get("onAccounts") or (
                        logged.get("hasSignIn") and not logged.get("logged"))):
                    expired_polls += 1
                    if expired_polls >= 3:
                        return {"ok": False, "length": st.get("length", 0),
                                "reason": "session_expired",
                                "continues": continues,
                                "exit_code": EXIT_SESSION_EXPIRED,
                                "warning": "session_expired_during_wait",
                                "state": st}
                else:
                    expired_polls = 0

            changed = state_changed(baseline, st, saw_streaming)
            if not changed:
                last_len = st.get("length", 0)
                stable_since = None
                time.sleep(poll)
                continue
            if not started:
                if st.get("count", 0) == 0:
                    time.sleep(poll)
                    continue
                started = True

            if st.get("length", 0) != last_len:
                last_len = st.get("length", 0)
                stable_since = None
            elif not st.get("streaming") and not st.get("thinking"):
                stable_since = stable_since or time.time()
                stable_for = time.time() - stable_since
                complete = st.get("complete", True)
                if self.spec.complete_mode == "footer":
                    complete = int(st.get("footers") or 0) > int(
                        (baseline or {}).get("footers", 0))
                if stable_for >= settle and st.get("length", 0) > 0 and complete:
                    if (continues < int(self._arg("max_continues", 2))
                            and self._eval(page, "JS_CONTINUE", False)):
                        continues += 1
                        last_len = -1
                        stable_since = None
                        page.wait_for_timeout(500)
                        continue
                    return {"ok": True, "length": st["length"],
                            "continues": continues}
                # Marcador de conclusao pode falhar no DOM real: aceita apos
                # estabilidade longa, mas com warning (nunca calado).
                if (self.spec.complete_mode != "stable"
                        and stable_for >= max(settle, 8)
                        and st.get("length", 0) > 0):
                    return {"ok": True, "length": st["length"],
                            "continues": continues,
                            "warning": "accepted_without_complete_marker"}
            else:
                stable_since = None
            time.sleep(poll)

        if (self.spec.complete_mode != "stable" and changed and last_len > 0
                and stable_since is not None
                and not last_st.get("streaming")):
            return {"ok": True, "length": last_len, "continues": continues,
                    "warning": "timeout_but_content_captured"}
        return {"ok": False, "length": last_len, "reason": "timeout",
                "continues": continues, "exit_code": EXIT_TIMEOUT,
                "state": {k: last_st.get(k) for k in
                          ("count", "length", "streaming", "thinking",
                           "complete", "footers", "error_kind")}}

    def _extract(self, page) -> dict:
        data = page.evaluate(self.js["JS_EXTRACT"])
        if not data:
            return {"text": "", "blocks": [], "url": page.url}
        if not data.get("blocks"):
            data["blocks"] = [
                {"index": i, "lang": (m.group(1) or "").strip(),
                 "code": m.group(2)}
                for i, m in enumerate(RE_FENCE.finditer(data.get("text", "")))
            ]
        return data

    # ---------------------------------------------------------------- run
    def run(self, page_factory=None) -> int:
        """Executa a ponte. ``page_factory`` injeta pagina fake (testes
        offline); sem ele usa Playwright de verdade."""
        prompt = None
        if not self._arg("dry_run", False):
            prompt = self._prompt()
            if prompt is None:
                return EXIT_NO_PROMPT

        if page_factory is not None:
            ctx, page = page_factory(self)
            return self._run_with_page(ctx, page, prompt)

        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            ctx = self._launch(pw)
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            return self._run_with_page(ctx, page, prompt)

    def _run_with_page(self, ctx, page, prompt) -> int:
        try:
            if not self._ensure_logged(page):
                if not self._wait_login(ctx, page):
                    self._diagnose(page, "login_failed")
                    print("ERRO: login nao concluido.", file=sys.stderr)
                    return EXIT_LOGIN
                self._renavigate(page, self._target_url())

            if not self._ensure_clear(ctx, page,
                                      renavigate_to=self._target_url()):
                self._diagnose(page, "captcha_failed")
                print("ERRO: desafio/CAPTCHA nao resolvido.", file=sys.stderr)
                return EXIT_CAPTCHA

            if self._arg("dry_run", False):
                print(json.dumps({
                    "status": "ready", "logged_in": True,
                    "provider": self.spec.name,
                    "provider_status": self.spec.status,
                    "experimental": self.spec.experimental,
                    "profile": str(self.profile)}))
                return EXIT_OK

            new_chat = bool(self._arg("new_chat", False)) \
                or not self._arg("chat_url", None)
            if new_chat:
                self._new_chat(page)
                if self.spec.pre_send_hook == "qwen_coder":
                    with contextlib.suppress(Exception):
                        if page.evaluate(JS_CODER):
                            page.wait_for_timeout(1500)
            else:
                self._renavigate(page, self._target_url())

            self._baseline = capture_baseline(page, self.js["JS_STATE"])
            if self._baseline is None:      # DOM ainda carregando: 1 retry
                page.wait_for_timeout(800)
                self._baseline = capture_baseline(page, self.js["JS_STATE"])
            t0 = time.time()
            try:
                self._send(page, prompt)
            except SelectorNotFound as exc:
                self._diagnose(page, "selector_not_found")
                print(f"ERRO: {exc}", file=sys.stderr)
                return EXIT_SELECTOR_NOT_FOUND
            except SendNotConfirmed as exc:
                self._diagnose(page, "send_not_confirmed")
                print(f"ERRO: {exc}", file=sys.stderr)
                return EXIT_SEND_NOT_CONFIRMED

            if not self._ensure_clear(ctx, page):
                self._diagnose(page, "captcha_failed")
                print("ERRO: desafio/CAPTCHA nao resolvido.", file=sys.stderr)
                return EXIT_CAPTCHA

            state = self._wait_done(page)
            elapsed = round(time.time() - t0, 1)
            if not state["ok"]:
                self._diagnose(page, state.get("reason", "wait_failed"),
                               state.get("state"))
                print(f"ERRO: sem resposta aproveitavel "
                      f"({state.get('reason')}, {state.get('length')} chars).",
                      file=sys.stderr)
                return int(state.get("exit_code", EXIT_TIMEOUT))

            data = self._extract(page)
            if not (data.get("text") or "").strip():
                self._diagnose(page, "empty_response", state)
                print("ERRO: resposta vazia.", file=sys.stderr)
                return EXIT_EMPTY

            report = self._persist(data, prompt, elapsed,
                                   state.get("continues", 0),
                                   warning=state.get("warning"))
            self._print_report(report, data)
            if report.get("exit_code"):
                print(f"ERRO: resposta nao aproveitavel "
                      f"({report.get('warning')}).", file=sys.stderr)
                return int(report["exit_code"])
            return EXIT_OK
        except SelectorNotFound as exc:
            self._diagnose(page, "selector_not_found")
            print(f"ERRO: {exc}", file=sys.stderr)
            return EXIT_SELECTOR_NOT_FOUND
        except Exception as exc:    # nunca traceback pelado sem diagnostico
            self._diagnose(page, "bridge_error")
            print(f"ERRO inesperado na ponte {self.spec.name}: "
                  f"{type(exc).__name__}: {exc}", file=sys.stderr)
            return EXIT_BRIDGE_ERROR
        finally:
            with contextlib.suppress(Exception):
                ctx.close()

    # ------------------------------------------------------------- helpers
    def _prompt(self) -> str | None:
        if self._arg("prompt", None):
            return self.args.prompt
        if self._arg("prompt_file", None):
            return Path(self.args.prompt_file).read_text(encoding="utf-8")
        print("ERRO: informe --prompt, --prompt-file ou --followup-file.",
              file=sys.stderr)
        return None

    def _expected_names_from_prompt(self, prompt: str) -> list[str]:
        names: list[str] = []
        for m in re.finditer(rf"`([A-Za-z0-9_./\\-]+\.(?:{CODE_EXTS}))`", prompt):
            safe = sanitize_name(m.group(1))
            if safe and safe not in names:
                names.append(safe)
        for m in re.finditer(rf"^\s*#\s*([A-Za-z0-9_./\\-]+\.(?:{CODE_EXTS}))\s*$",
                             prompt, re.M):
            safe = sanitize_name(m.group(1))
            if safe and safe not in names:
                names.append(safe)
        return names

    def _recover_block_names(self, written: list[str], prompt: str,
                             data: dict) -> list[str]:
        if not written:
            return written
        paths = [Path(p) for p in written]
        generic = [p for p in paths if re.match(r"^block_\d+\.", p.name)]
        if not generic:
            return written
        expected = self._expected_names_from_prompt(prompt)
        py_expected = [n for n in expected if n.lower().endswith(".py")]
        if len(py_expected) == 1:
            target_name = py_expected[0]
            candidates = [p for p in paths
                          if p.suffix.lower() in (".py", ".txt")]
            if candidates:
                def score(pth: Path) -> tuple[int, int]:
                    try:
                        txt = pth.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        txt = ""
                    pyish = int(bool(re.search(
                        r"^\s*(def|class|import|from)\s", txt, re.M)))
                    return (pyish, len(txt))
                best = max(candidates, key=score)
                target = self.out_dir / target_name
                if not target.exists() or self._arg("overwrite", False):
                    try:
                        content = best.read_text(encoding="utf-8",
                                                 errors="replace")
                        target.write_text(content, encoding="utf-8")
                        return [str(target) if pth == best else str(pth)
                                for pth in paths]
                    except OSError:
                        return written
        return written

    def _persist(self, data: dict, prompt: str, elapsed: float,
                 continues: int = 0, warning: str | None = None) -> dict:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        (self.out_dir / "response.md").write_text(data["text"], encoding="utf-8")
        (self.out_dir / "prompt.txt").write_text(prompt, encoding="utf-8")
        (self.out_dir / f"response_{stamp}.md").write_text(
            data["text"], encoding="utf-8")

        blocks = list(data.get("blocks") or [])
        split = bool(self._arg("split", False))
        if not blocks and split:
            blocks = self._recover_plain_text_block(data, prompt)

        written = []
        for b in blocks:
            if split:
                rel = guess_filename(b["code"], b["lang"], b["index"])
            else:
                ext = {"python": "py", "javascript": "js",
                       "typescript": "ts"}.get((b["lang"] or "").lower(), "txt")
                rel = f"block_{b['index'] + 1:02d}.{ext}"
            path = write_unique(self.out_dir, rel, b["code"],
                                overwrite=bool(self._arg("overwrite", False)))
            written.append(str(path))
        written = self._recover_block_names(written, prompt, data)

        class_warning, exit_code = classify_response(
            data.get("text") or "", len(written), split)
        warnings = [w for w in (warning, class_warning) if w]
        meta = {
            "timestamp": stamp,
            "provider": self.spec.name,
            "provider_status": self.spec.status,
            "elapsed_s": elapsed,
            "continues": continues,
            "chars": len(data["text"]),
            "blocks": len(data.get("blocks") or []),
            "files": written,
            "chat_url": data.get("url", ""),
            "out_dir": str(self.out_dir),
            # Telemetria da tarefa (caminho chat): tempo/rodadas/chars.
            # "approved" e preenchido pelo loop apos o pytest; a ponte
            # sozinha nao sabe o veredito.
            "telemetry": {
                "provider": self.spec.name,
                "round": self._arg("round", None),
                "wall_time_s": elapsed,
                "prompt_chars": len(prompt),
                "response_chars": len(data["text"]),
                "chars_estimated": len(prompt) + len(data["text"]),
                "continues": continues,
                "approved": None,
            },
        }
        if warnings:
            meta["warning"] = ";".join(warnings)
        if self._diagnostics:
            meta["diagnostics"] = list(self._diagnostics)
        (self.out_dir / "meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        report = dict(meta)
        report["exit_code"] = exit_code
        return report

    def _recover_plain_text_block(self, data: dict, prompt: str) -> list[dict]:
        """Resposta sem cercas mas com codigo Python puro p/ 1 arquivo."""
        text = data.get("text") or ""
        expected = [n for n in self._expected_names_from_prompt(prompt)
                    if n.lower().endswith(".py")]
        if not re.search(r"^\s*(def|class|import|from)\s", text, re.MULTILINE):
            return []
        code = text.strip()
        lines = code.splitlines()
        target_name = None
        if lines:
            first = lines[0].strip().strip("`").strip()
            for n in expected:
                if first.lower() == n.lower() \
                        or Path(first).name.lower() == Path(n).name.lower():
                    target_name = n
                    code = "\n".join(lines[1:]).lstrip("\n")
                    lines = code.splitlines()
                    break
        if target_name is None and lines:
            m = re.match(r"^\s*#\s*([A-Za-z0-9_./\\-]+\.py)\s*$", lines[0])
            if m:
                cand = sanitize_name(m.group(1))
                if cand:
                    for n in expected:
                        if Path(n).name.lower() == Path(cand).name.lower():
                            target_name = n
                            break
                    if target_name is None and len(expected) == 1:
                        target_name = cand
        if target_name is None and len(expected) == 1:
            target_name = expected[0]
        if target_name:
            return [{"index": 0, "lang": "python", "code": code}]
        return []

    def _print_report(self, meta: dict, data: dict) -> None:
        if self._arg("json", False):
            print(json.dumps(meta, ensure_ascii=False))
            return
        if meta.get("warning"):
            print(f"AVISO: {meta['warning']}")
        print(f"ok | {meta['chars']} chars | {meta['blocks']} bloco(s) | "
              f"{meta['elapsed_s']}s | {meta['out_dir']}")
        for f in meta["files"]:
            print(f"  -> {f}")
        preview = int(self._arg("preview", 200))
        if preview > 0:
            head = data["text"].strip().replace("\n", " ")[:preview]
            print(f"  preview: {head}")


_JS_NEW_CHAT = r"""
() => {
  const b = [...document.querySelectorAll('button, a')].find(e => {
    const l = ((e.getAttribute('aria-label') || '') + ' ' +
               (e.innerText || '')).toLowerCase();
    return l.includes('new chat') || l.includes('nova conversa') ||
           l.includes('novo chat');
  });
  if (b) { b.click(); return true; }
  return false;
}
"""


def build_parser(spec: ProviderSpec) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description=f"Envia um prompt ao chat web do {spec.label} e grava a "
                    "resposta em disco sem imprimi-la (economia de contexto). "
                    f"Estado da ponte: {spec.status}.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--prompt", help="prompt inline")
    p.add_argument("--prompt-file", help="arquivo com o prompt")
    p.add_argument("--followup-file",
                   help="arquivo enviado como segundo turno (ex.: traceback)")
    p.add_argument("--chat-url", help="continuar uma conversa existente por URL")
    p.add_argument("--out-dir", default="out",
                   help="destino dos artefatos (default: out)")
    p.add_argument("--profile", default=spec.profile,
                   help="perfil persistente do navegador")
    p.add_argument("--login", action="store_true",
                   help="abre o navegador e aguarda login")
    p.add_argument("--dry-run", action="store_true",
                   help="so verifica o estado de login")
    p.add_argument("--new-chat", action="store_true", help="abre conversa nova")
    p.add_argument("--split", action="store_true",
                   help="usa o nome de arquivo declarado em cada bloco")
    p.add_argument("--overwrite", action="store_true",
                   help="sobrescreve arquivos existentes (ciclo de revisao)")
    p.add_argument("--headless", action="store_true",
                   help="sem janela (mais chance de bloqueio do provider)")
    p.add_argument("--settle", type=float, default=3.0,
                   help="segundos de texto estavel p/ considerar pronta")
    p.add_argument("--timeout", type=int, default=300,
                   help="timeout total da espera em segundos")
    p.add_argument("--login-timeout", type=int, default=300,
                   help="segundos esperando o login manual")
    p.add_argument("--captcha-timeout", type=int, default=180,
                   help="segundos esperando a resolucao manual de CAPTCHA")
    p.add_argument("--max-continues", type=int, default=2,
                   help="quantas vezes clicar em 'Continuar gerando'")
    p.add_argument("--preview", type=int, default=200,
                   help="chars de preview no stdout (0 = nenhum)")
    p.add_argument("--json", action="store_true", help="relatorio em JSON")
    p.add_argument("--round", type=int, default=None,
                   help="numero da rodada (telemetria no meta.json)")
    p.add_argument("--poll-interval", type=float, default=0.4,
                   help=argparse.SUPPRESS)
    p.add_argument("--send-retry-backoff", type=float, default=1.0,
                   help=argparse.SUPPRESS)
    p.add_argument("--login-grace", type=float, default=20.0,
                   help=argparse.SUPPRESS)
    return p


def main_for(spec: ProviderSpec, argv=None) -> int:
    args = build_parser(spec).parse_args(argv)
    if args.login:
        args.dry_run = True
    if args.followup_file:
        body = Path(args.followup_file).read_text(encoding="utf-8")
        base = args.prompt or (
            Path(args.prompt_file).read_text(encoding="utf-8")
            if args.prompt_file else "")
        args.prompt = (base + "\n\n" if base else "") + (
            "Corrija o codigo anterior. Saida do teste:\n\n" + body)
    return Bridge(spec, args).run()
