#!/usr/bin/env python3
"""
zai_bridge.py — ponte entre um prompt local e o chat web do Z.ai.

Contrato de economia de token: este script NUNCA imprime a resposta completa.
A resposta e os blocos de codigo vao para arquivo; o stdout recebe apenas um
relatorio compacto (contagens, caminhos, preview curto).

Uso tipico:
    python zai_bridge.py --login
    python zai_bridge.py --prompt-file prompts/spec.md --new-chat --split
    python zai_bridge.py --followup-file logs/pytest_err.txt --chat-url <url>
"""

from __future__ import annotations

import argparse
import contextlib
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from bridge_common import capture_baseline, classify_response, state_changed

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ZAI_URL = "https://chat.z.ai/"
SEL_INPUT = ('textarea, div[contenteditable="true"][role="textbox"], div[contenteditable="true"], [data-placeholder]')

# ---------------------------------------------------------------- JS helpers

# Estado da conversa: tamanho do texto da ultima resposta + se ainda esta gerando.
JS_STATE = r"""
() => {
  const nodes = [...document.querySelectorAll('[data-message-author-role="assistant"], [class*="message"], article, .prose, [class*="markdown"]')]
    .filter(e => { const t=(e.innerText||'').trim(); return t.length > 20 && (e.querySelector('pre,code,[class*="markdown"]') || t.length > 80); });
  const pres = [...document.querySelectorAll('pre')].filter(e => (e.innerText||'').trim().length > 20);
  const last = nodes[nodes.length - 1] || (pres.length ? pres[pres.length - 1].closest('div,article,section,main') : null);
  const stopVisible = [...document.querySelectorAll('button, [role="button"]')].some(b => {
    const l = ((b.getAttribute('aria-label') || '') + ' ' + (b.innerText || '')).toLowerCase();
    return (l.includes('stop') || l.includes('停止') || l.includes('parar')) && !b.disabled && b.offsetParent !== null;
  });
  const txt = last ? (last.innerText || '') : (pres.length ? pres[pres.length-1].innerText : '');
  return { count: nodes.length || pres.length, length: txt.length, streaming: stopVisible, complete: (nodes.length>0||pres.length>0) };
}
"""

# Extrai a ultima resposta: texto integral + blocos de codigo, preservando a ordem.
JS_EXTRACT = r"""
() => {
  const nodes = [...document.querySelectorAll('[data-message-author-role="assistant"], [class*="message"], article, .prose, [class*="markdown"]')]
    .filter(e => { const t=(e.innerText||'').trim(); return t.length > 20 && (e.querySelector('pre,code,[class*="markdown"]') || t.length > 80); });
  let last = nodes[nodes.length - 1] || null;
  const presAll = [...document.querySelectorAll('pre')];
  if (!last && presAll.length) last = presAll[presAll.length - 1].closest('div,article,section,main') || document.body;
  if (!last) return null;
  const hosts = [...last.querySelectorAll('pre')];
  const blocks = hosts.map((el, i) => {
    const codeEl = el.querySelector('code') || el;
    const lm = String(codeEl.className || '').match(/language-([\w+-]+)/);
    const head = el.querySelector('[class*="language"], [class*="header"]');
    let lang = lm ? lm[1] : (head ? (head.innerText || '').trim().split('\n')[0] : '');
    lang = lang.replace(/^(copy|code|edit|run)\s*/i, '').trim();
    return { index: i, lang, code: codeEl.innerText || '' };
  });
  const md = last.querySelector('[class*="markdown"], .markdown, .prose');
  return { text: ((md || last).innerText || ''), blocks, url: location.href };
}
"""

# Clique no botao de enviar, tolerante a idioma e a mudancas de classe.
# Desafio anti-bot / CAPTCHA do Google. Nao tentamos resolver: apenas detectamos
# e abrimos a janela para o usuario, sem loop cego de tentativas.
JS_CHALLENGE = r"""
() => {
  const txt = (document.body.innerText || '').toLowerCase();
  const markers = [
    'verifique se você é humano', 'verifique se voce e humano',
    'verify you are human', 'unusual traffic', 'tráfego incomum',
    'captcha', 'desafio de segurança', 'security check', 'are you a robot'
  ];
  const hit = markers.find(m => txt.includes(m)) || null;
  const frame = !!document.querySelector(
    'iframe[src*="recaptcha"], iframe[title*="captcha"], iframe[src*="challenge"]'
  );
  return { challenge: !!hit || frame, reason: hit || (frame ? 'iframe' : null) };
}
"""

# Botao "Continuar gerando" aparece quando a resposta foi cortada por limite.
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
  const all = [...document.querySelectorAll('button, [role="button"], [class*="send"]')];
  const b = all.find(e => {
    const l = ((e.getAttribute('aria-label') || '') + ' ' +
               (e.getAttribute('data-testid') || '') + ' ' +
               String(e.className || '')).toLowerCase();
    const hit = l.includes('send') || l.includes('enviar') ||
                l.includes('submit') || l.includes('发送');
    return hit && !e.disabled && e.offsetParent !== null;
  });
  if (b) { b.click(); return true; }
  return false;
}
"""

JS_LOGGED = r"""
() => {
  const hasInput = !!document.querySelector('textarea, div[contenteditable="true"][role="textbox"], div[contenteditable="true"]');
  const hasSignIn = [...document.querySelectorAll('a, button')].some(e => {
    const t = ((e.innerText || '') + ' ' + (e.getAttribute('aria-label') || '')).trim().toLowerCase();
    return t === 'log in' || t === 'sign in' || t === 'entrar' || t === 'login' || t === 'sign up' || t === '登录' || t === '注册';
  });
  const onAccounts = /login|auth|accounts\.|signin|signup/.test(location.href.toLowerCase());
  const hasAvatar = !!document.querySelector('[class*="avatar"], [class*="user"], img[class*="avatar"]');
  return { hasAvatar: hasAvatar || hasInput, hasInput, hasSignIn, onAccounts };
}
"""

# ------------------------------------------------------------------- arquivos

CODE_EXTS = (
    "py|js|mjs|cjs|ts|tsx|jsx|json|html|htm|css|scss|sh|ps1|bat|sql|yml|yaml|"
    "toml|ini|cfg|md|txt|java|kt|go|rs|c|h|cpp|hpp|cs|rb|php|swift|lua|r|dart"
)
RE_NAME_COMMENT = re.compile(
    rf"^\s*(?:#|//|--|;|/\*+|\*)\s*([A-Za-z0-9_./\\-]+\.(?:{CODE_EXTS}))\s*(?:\*/)?\s*$"
)
RE_NAME_HEADING = re.compile(rf"^\s*#{{1,6}}\s+`?([A-Za-z0-9_./\\-]+\.(?:{CODE_EXTS}))`?\s*$")
RE_NAME_BACKTICK = re.compile(rf"`([A-Za-z0-9_./\\-]+\.(?:{CODE_EXTS}))`")
RE_FENCE = re.compile(r"```([A-Za-z0-9_+-]*)\s*\n(.*?)```", re.S)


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


RE_BARE_FILENAME = re.compile(
    rf"^\s*([A-Za-z0-9_./\\-]+\.(?:{CODE_EXTS}))\s*$"
)


def guess_filename(block_text: str, lang: str, index: int) -> str:
    """Descobre o nome do arquivo pelo proprio bloco, ou gera um generico."""
    lines = [ln for ln in block_text.splitlines() if ln.strip()][:10]
    for ln in lines:
        for rx in (RE_NAME_COMMENT, RE_NAME_HEADING, RE_NAME_BACKTICK, RE_BARE_FILENAME):
            m = rx.match(ln)
            if m:
                safe = sanitize_name(m.group(1))
                if safe:
                    return safe
    ext = {
        "python": "py", "py": "py", "javascript": "js", "js": "js",
        "typescript": "ts", "ts": "ts", "bash": "sh", "shell": "sh",
        "powershell": "ps1", "html": "html", "css": "css", "json": "json",
        "sql": "sql", "yaml": "yml", "yml": "yml", "markdown": "md", "md": "md",
    }.get((lang or "").lower(), "txt")
    return f"block_{index + 1:02d}.{ext}"


def write_unique(out_dir: Path, rel: str, content: str, overwrite: bool = False) -> Path:
    """Grava o arquivo; colisao ganha sufixo _2, _3... salvo em modo overwrite."""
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


# --------------------------------------------------------------------- ponte

class Bridge:
    def __init__(self, args):
        self.args = args
        self.profile = Path(args.profile).expanduser().resolve()
        self.out_dir = Path(args.out_dir).expanduser().resolve()
        self._baseline: dict | None = None

    def _launch(self, pw):
        self.profile.mkdir(parents=True, exist_ok=True)
        common = dict(
            user_data_dir=str(self.profile),
            headless=self.args.headless,
            args=["--disable-blink-features=AutomationControlled", "--start-maximized"],
            no_viewport=True,
        )
        # Chrome real preserva a sessao Google de forma mais estavel que o Chromium.
        try:
            ctx = pw.chromium.launch_persistent_context(channel="chrome", **common)
        except Exception:
            ctx = pw.chromium.launch_persistent_context(**common)
        ctx.set_default_timeout(self.args.timeout * 1000)
        return ctx

    def _challenge_state(self, page) -> dict:
        try:
            return page.evaluate(JS_CHALLENGE)
        except Exception:
            return {"challenge": False, "reason": None}

    def _logged_state(self, page) -> dict:
        try:
            return page.evaluate(JS_LOGGED)
        except Exception:
            return {"hasAvatar": False, "hasSignIn": True, "onAccounts": False,
                    "hasInput": False}

    def _wait_challenge(self, ctx, page) -> bool:
        """Espera o usuario resolver o desafio no navegador, sem tentar burla-lo."""
        print("DESAFIO/CAPTCHA detectado. Resolva na janela do Chrome; "
              "aguardando sem reenviar o prompt.", flush=True)
        shot = self.profile.parent / "captcha_zai.png"
        with contextlib.suppress(Exception):
            page.screenshot(path=str(shot))
            print(f"  captura: {shot}", flush=True)

        deadline = time.time() + float(self.args.captcha_timeout)
        while time.time() < deadline:
            for candidate in [page] + [p for p in ctx.pages if p is not page]:
                st = self._challenge_state(candidate)
                logged = self._logged_state(candidate)
                if (not st["challenge"] and logged["hasAvatar"]
                        and logged["hasInput"] and not logged["onAccounts"]):
                    print("  desafio resolvido.", flush=True)
                    return True
            page.wait_for_timeout(1000)
        print("TIMEOUT esperando resolucao do desafio.", flush=True)
        return False

    def _ensure_clear(self, ctx, page) -> bool:
        """Garante que nao ha CAPTCHA antes de seguir."""
        if not self._challenge_state(page)["challenge"]:
            return True
        return self._wait_challenge(ctx, page)

    def _ensure_logged(self, page) -> bool:
        """Confirma sessao Google pelo avatar de conta, nao pela caixa de texto."""
        page.goto(self.args.chat_url or ZAI_URL, wait_until="domcontentloaded")
        deadline = time.time() + 20
        while time.time() < deadline:
            try:
                st = page.evaluate(JS_LOGGED)
            except Exception:
                page.wait_for_timeout(500)
                continue
            if st["onAccounts"] or st["hasSignIn"]:
                return False
            if st["hasAvatar"] and st["hasInput"]:
                return True
            page.wait_for_timeout(500)
        return False

    def _wait_login(self, ctx, page) -> bool:
        """Espera o usuario concluir o login no navegador, sem exigir terminal."""
        print("LOGIN: faca o login na janela do Chrome que abriu. "
              "Detectarei automaticamente (sem precisar apertar Enter).", flush=True)
        deadline = time.time() + float(self.args.login_timeout)
        while time.time() < deadline:
            for candidate in ([page] + [p for p in ctx.pages if p is not page]):
                try:
                    st = candidate.evaluate(JS_LOGGED)
                except Exception:
                    continue
                if (st["hasAvatar"] and st["hasInput"]
                        and not st["hasSignIn"] and not st["onAccounts"]):
                    print("LOGIN detectado.", flush=True)
                    return True
            page.wait_for_timeout(1000)
        print("TIMEOUT esperando login.", flush=True)
        return False

    def _new_chat(self, page) -> None:
        # A rota /app abre uma conversa nova; clicar em "New chat" e o fallback.
        page.goto(ZAI_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(800)
        clicked = page.evaluate(
            """() => {
                const b = [...document.querySelectorAll('button, a')].find(e => {
                    const l = ((e.getAttribute('aria-label') || '') + ' ' + (e.innerText || '')).toLowerCase();
                    return l.includes('new chat') || l.includes('nova conversa') || l.includes('novo chat');
                });
                if (b) { b.click(); return true; }
                return false;
            }"""
        )
        if clicked:
            page.wait_for_timeout(800)

    def _dismiss_overlays(self, page) -> None:
        # fecha modais/onboarding que bloqueiam o chat (comum no Z.ai)
        for _ in range(3):
            try:
                closed = page.evaluate(r"""() => {
                  const btn = [...document.querySelectorAll('button,[role=button]')].find(b => {
                    const t=((b.innerText||'')+' '+(b.getAttribute('aria-label')||'')).toLowerCase();
                    return /close|fechar|got it|entendi|skip|pular|dismiss|×|x/.test(t) && b.offsetParent !== null;
                  });
                  if (btn) { btn.click(); return true; }
                  const overlay = document.querySelector('[data-slot="dialog-overlay"], [class*="modal"], [class*="overlay"]');
                  if (overlay) { return false; }
                  return false;
                }""")
            except Exception:
                closed = False
            if not closed:
                break
            page.wait_for_timeout(400)
        try:
            page.keyboard.press('Escape')
            page.wait_for_timeout(200)
        except Exception:
            pass

    def _send(self, page, text: str) -> None:
        page.wait_for_selector(SEL_INPUT, timeout=30000)
        self._dismiss_overlays(page)
        box = page.locator(SEL_INPUT).first
        try:
            box.click(timeout=5000)
        except Exception:
            self._dismiss_overlays(page)
            box.click(timeout=10000)
        page.wait_for_timeout(200)
        # insert_text e muito mais rapido que type() e dispara eventos de input.
        page.keyboard.insert_text(text)
        page.wait_for_timeout(500)

        if not page.evaluate(JS_SEND):
            box.click()
            page.keyboard.press("Enter")
        page.wait_for_timeout(600)

    def _wait_done(self, page) -> dict:
        settle = float(self.args.settle)
        deadline = time.time() + float(self.args.timeout)
        last_len = -1
        stable_since = None
        started = False
        continues = 0
        last_st = {}
        baseline = getattr(self, "_baseline", None)
        saw_streaming = False
        changed = False

        while time.time() < deadline:
            st = page.evaluate(JS_STATE)
            if st.get("streaming"):
                saw_streaming = True
            changed = state_changed(baseline, st, saw_streaming)
            if not changed:
                # Ainda e a resposta anterior (ou nenhuma): nao acumula
                # tempo estavel nem aceita fallback sobre ela.
                last_len = st["length"]
                stable_since = None
                last_st = st
                time.sleep(0.4)
                continue
            if not started:
                if st["count"] == 0:
                    time.sleep(0.4)
                    continue
                started = True

            if st["length"] != last_len:
                last_len = st["length"]
                stable_since = None
            elif not st["streaming"]:
                stable_since = stable_since or time.time()
                stable_for = time.time() - stable_since
                if (stable_for >= settle and st["length"] > 0
                        and st.get("complete", True)):
                    # Resposta truncada: alguns chats mostram "Continuar gerando".
                    if (continues < int(self.args.max_continues)
                            and page.evaluate(JS_CONTINUE)):
                        continues += 1
                        last_len = -1
                        stable_since = None
                        page.wait_for_timeout(500)
                        continue
                    return {"ok": True, "length": st["length"],
                            "continues": continues}
                # fallback: footer/complete marker pode falhar no DOM; não travar
                # para sempre quando o texto já estabilizou sem streaming.
                if stable_for >= max(settle, 8) and st["length"] > 0:
                    return {"ok": True, "length": st["length"],
                            "continues": continues,
                            "warning": "accepted_without_complete_marker"}
            else:
                stable_since = None
            last_st = st
            time.sleep(0.4)

        # safety net: timeout com conteúdo estável/não-streaming não deve ser perdido
        if changed and last_len > 0 and stable_since is not None and not (last_st or {}).get("streaming", True):
            return {"ok": True, "length": last_len, "continues": continues,
                    "warning": "timeout_but_content_captured"}
        return {"ok": False, "length": last_len, "reason": "timeout",
                "continues": continues,
                "state": {k: (last_st or {}).get(k) for k in ("count", "streaming", "complete")}}

    def _extract(self, page) -> dict:
        data = page.evaluate(JS_EXTRACT)
        if not data:
            return {"text": "", "blocks": [], "url": page.url}
        # Fallback: alguns renders nao expoem <code-block>; parseia cercas do texto.
        if not data["blocks"]:
            data["blocks"] = [
                {"index": i, "lang": (m.group(1) or "").strip(), "code": m.group(2)}
                for i, m in enumerate(RE_FENCE.finditer(data["text"]))
            ]
        return data

    def run(self) -> int:
        from playwright.sync_api import sync_playwright

        prompt = None
        if not self.args.dry_run:
            prompt = self._prompt()
            if prompt is None:
                return 5

        with sync_playwright() as pw:
            ctx = self._launch(pw)
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()

                if not self._ensure_logged(page):
                    if not self._wait_login(ctx, page):
                        print("ERRO: login nao concluido.", file=sys.stderr)
                        return 2

                if not self._ensure_clear(ctx, page):
                    print("ERRO: desafio/CAPTCHA nao resolvido.", file=sys.stderr)
                    return 6

                if self.args.dry_run:
                    print(json.dumps({"status": "ready", "logged_in": True,
                                      "profile": str(self.profile)}))
                    return 0

                if self.args.new_chat or not self.args.chat_url:
                    self._new_chat(page)

                # A3: baseline pre-envio — sem ele o resume captura a
                # resposta anterior estavel e declara sucesso.
                self._baseline = capture_baseline(page, JS_STATE)
                t0 = time.time()
                self._send(page, prompt)
                if not self._ensure_clear(ctx, page):
                    print("ERRO: desafio/CAPTCHA nao resolvido.", file=sys.stderr)
                    return 6
                state = self._wait_done(page)
                elapsed = round(time.time() - t0, 1)

                if not state["ok"]:
                    print(f"ERRO: sem resposta estavel ({state.get('reason')}, "
                          f"{state.get('length')} chars).", file=sys.stderr)
                    return 3

                data = self._extract(page)
                if not data["text"].strip():
                    print("ERRO: resposta vazia.", file=sys.stderr)
                    return 4

                report = self._persist(data, prompt, elapsed,
                                       state.get("continues", 0),
                                       warning=state.get("warning"))
                self._print_report(report, data)
                if report.get("exit_code"):
                    print(f"ERRO: resposta nao aproveitavel "
                          f"({report.get('warning')}).", file=sys.stderr)
                    return int(report["exit_code"])
                return 0
            finally:
                ctx.close()

    # ---------------------------------------------------------------- helpers

    def _prompt(self) -> str | None:
        if self.args.prompt:
            return self.args.prompt
        if self.args.prompt_file:
            return Path(self.args.prompt_file).read_text(encoding="utf-8")
        print("ERRO: informe --prompt, --prompt-file ou --followup-file.", file=sys.stderr)
        return None

    def _expected_names_from_prompt(self, prompt: str) -> list[str]:
        names: list[str] = []
        for m in re.finditer(rf"`([A-Za-z0-9_./\\-]+\.(?:{CODE_EXTS}))`", prompt):
            safe = sanitize_name(m.group(1))
            if safe and safe not in names:
                names.append(safe)
        for m in re.finditer(rf"^\s*#\s*([A-Za-z0-9_./\\-]+\.(?:{CODE_EXTS}))\s*$", prompt, re.M):
            safe = sanitize_name(m.group(1))
            if safe and safe not in names:
                names.append(safe)
        return names

    def _recover_block_names(self, written: list[str], prompt: str, data: dict) -> list[str]:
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
            candidates = [p for p in paths if p.suffix.lower() in (".py", ".txt")]
            if candidates:
                def score(pth: Path) -> tuple[int, int]:
                    try:
                        txt = pth.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        txt = ""
                    pyish = int(bool(re.search(r"^\s*(def|class|import|from)\s", txt, re.M)))
                    return (pyish, len(txt))
                best = max(candidates, key=score)
                target = self.out_dir / target_name
                if not target.exists() or self.args.overwrite:
                    try:
                        content = best.read_text(encoding="utf-8", errors="replace")
                        target.write_text(content, encoding="utf-8")
                        new_written = []
                        replaced = False
                        for pth in paths:
                            if pth == best:
                                new_written.append(str(target))
                                replaced = True
                            else:
                                new_written.append(str(pth))
                        if not replaced:
                            new_written.append(str(target))
                        return new_written
                    except OSError:
                        return written
        return written

    def _persist(self, data: dict, prompt: str, elapsed: float,
                 continues: int = 0, warning: str | None = None) -> dict:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        (self.out_dir / "response.md").write_text(data["text"], encoding="utf-8")
        (self.out_dir / "prompt.txt").write_text(prompt, encoding="utf-8")
        (self.out_dir / f"response_{stamp}.md").write_text(data["text"], encoding="utf-8")

        blocks = list(data.get("blocks") or [])
        if not blocks and self.args.split:
            text = data.get("text") or ""
            expected = [n for n in self._expected_names_from_prompt(prompt) if n.lower().endswith(".py")]
            pyish = bool(re.search(r"^\s*(def|class|import|from)\s", text, re.MULTILINE))
            code = text.strip()
            lines = code.splitlines()
            target_name = None
            # first line may be the bare filename
            if lines:
                first = lines[0].strip().strip("`").strip()
                first_base = Path(first).name.lower()
                for n in expected:
                    if first.lower() == n.lower() or first_base == Path(n).name.lower():
                        target_name = n
                        code = "\n".join(lines[1:]).lstrip("\n")
                        lines = code.splitlines()
                        break
            # or a '# filename.py' header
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
            # single expected python file
            if target_name is None and len(expected) == 1:
                target_name = expected[0]
            if target_name and pyish:
                blocks = [{"index": 0, "lang": "python", "code": code}]

        written = []
        for b in blocks:
            if self.args.split:
                rel = guess_filename(b["code"], b["lang"], b["index"])
            else:
                ext = {"python": "py", "javascript": "js", "typescript": "ts"}.get(
                    (b["lang"] or "").lower(), "txt")
                rel = f"block_{b['index'] + 1:02d}.{ext}"
            path = write_unique(self.out_dir, rel, b["code"], overwrite=self.args.overwrite)
            written.append(str(path))

        written = self._recover_block_names(written, prompt, data)

        meta = {
            "timestamp": stamp,
            "elapsed_s": elapsed,
            "continues": continues,
            "chars": len(data["text"]),
            "blocks": len(data["blocks"]),
            "files": written,
            "chat_url": data.get("url", ""),
            "out_dir": str(self.out_dir),
        }
        # A3: warning da captura e classificacao erro/sem-codigo
        # vao para o meta.json; exit != 0 nao e sucesso silencioso.
        class_warning, exit_code = classify_response(
            data.get("text") or "", len(written), bool(self.args.split))
        warnings = [w for w in (warning, class_warning) if w]
        if warnings:
            meta["warning"] = ";".join(warnings)
        (self.out_dir / "meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        report = dict(meta)
        report["exit_code"] = exit_code
        return report

    def _print_report(self, meta: dict, data: dict) -> None:
        if self.args.json:
            print(json.dumps(meta, ensure_ascii=False))
            return
        if meta.get("warning"):
            print(f"AVISO: {meta['warning']}")
        print(f"ok | {meta['chars']} chars | {meta['blocks']} bloco(s) | "
              f"{meta['elapsed_s']}s | {meta['out_dir']}")
        for f in meta["files"]:
            print(f"  -> {f}")
        if self.args.preview > 0:
            head = data["text"].strip().replace("\n", " ")[: self.args.preview]
            print(f"  preview: {head}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description="Envia um prompt ao chat web do Z.ai e grava a resposta em disco "
                    "sem imprimi-la (economia de contexto).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--prompt", help="prompt inline")
    p.add_argument("--prompt-file", help="arquivo com o prompt")
    p.add_argument("--followup-file", help="arquivo enviado como segundo turno (ex.: traceback)")
    p.add_argument("--chat-url", help="continuar uma conversa existente por URL")
    p.add_argument("--out-dir", default="out", help="destino dos artefatos (default: out)")
    p.add_argument("--profile", default=".profile_zai",
                   help="perfil persistente do Chrome (separado dos demais)")
    p.add_argument("--login", action="store_true", help="abre o navegador e aguarda login")
    p.add_argument("--dry-run", action="store_true", help="so verifica o estado de login")
    p.add_argument("--new-chat", action="store_true", help="abre conversa nova")
    p.add_argument("--split", action="store_true",
                   help="usa o nome de arquivo declarado em cada bloco")
    p.add_argument("--overwrite", action="store_true",
                   help="sobrescreve arquivos existentes (necessario no ciclo de revisao)")
    p.add_argument("--headless", action="store_true",
                   help="sem janela (mais chance de bloqueio do Google)")
    p.add_argument("--settle", type=float, default=3.0,
                   help="segundos de texto estavel para considerar a resposta pronta")
    p.add_argument("--timeout", type=int, default=300, help="timeout total em segundos")
    p.add_argument("--login-timeout", type=int, default=300,
                   help="segundos esperando o login manual no navegador")
    p.add_argument("--captcha-timeout", type=int, default=180,
                   help="segundos esperando a resolucao manual de CAPTCHA/desafio")
    p.add_argument("--max-continues", type=int, default=2,
                   help="quantas vezes clicar em 'Continuar gerando'")
    p.add_argument("--preview", type=int, default=200,
                   help="chars de preview no stdout (0 = nenhum)")
    p.add_argument("--json", action="store_true", help="relatorio em JSON")
    args = p.parse_args(argv)

    if args.login:
        args.dry_run = True

    if args.followup_file:
        body = Path(args.followup_file).read_text(encoding="utf-8")
        base = args.prompt or (
            Path(args.prompt_file).read_text(encoding="utf-8") if args.prompt_file else "")
        args.prompt = (base + "\n\n" if base else "") + (
            "Corrija o codigo anterior. Saida do teste:\n\n" + body)

    return Bridge(args).run()


if __name__ == "__main__":
    raise SystemExit(main())
