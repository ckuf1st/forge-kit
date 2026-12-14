"""Testes da fase de conserto das pontes (offline, sem site vivo).

Playwright/chromium nao estao utilizaveis na VM de desenvolvimento, entao:
- o harness de cenarios usa FakePage (fakes de pagina) rodando o run()
  inteiro da base: login, baseline, envio confirmado/retry, espera,
  extracao, persistencia, exit codes e diagnostico;
- os JS de estado/extracao/login rodam contra as fixtures HTML em
  examples/fixtures/ via DOM sintetico minimo em Node
  (tests/dom_harness.js). Isso NAO valida seletor contra o site real.
"""

import dataclasses
import importlib
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import bridge_base
import pytest

ROOT = Path(__file__).resolve().parents[1]
NAMES = ["chatgpt", "claude", "copilot", "deepseek", "gemini",
         "huggingchat", "kimi", "mistral", "qwen", "zai"]
READY = {"logged": True, "hasAvatar": True, "hasSignIn": False,
         "onAccounts": False, "hasInput": True}
SIGNED_OUT = {"logged": False, "hasAvatar": False, "hasSignIn": True,
              "onAccounts": False, "hasInput": True}
OLD = {"count": 1, "length": 100, "streaming": False, "thinking": False,
       "complete": True, "footers": 1, "error_kind": None, "error_text": ""}
NEW = {"count": 2, "length": 40, "streaming": False, "thinking": False,
       "complete": True, "footers": 2, "error_kind": None, "error_text": ""}
EXTRACT = {"text": "Segue:\n```python\n# app.py\nx = 42\n```",
           "blocks": [{"index": 0, "lang": "python",
                       "code": "# app.py\nx = 42\n"}],
           "url": "https://example.invalid/c/1"}


class FakeLocator:
    def __init__(self, page, selector):
        self.page, self.selector = page, selector
        self.first = self

    def count(self):
        return 1 if self.selector in self.page.available else 0

    def click(self, timeout=None):
        self.page.clicks.append(self.selector)


class FakeKeyboard:
    def __init__(self, page):
        self.page = page

    def insert_text(self, text):
        self.page.inserts.append(text)
        self.page.composer_text += text

    def press(self, key):
        self.page.keys.append(key)
        if key == "Enter" and self.page.enter_sends and self.page.composer_text:
            self.page.composer_text = ""
            self.page.sent += 1
        if key == "Backspace":
            self.page.composer_text = ""


class FakePage:
    """Pagina fake dirigida por sequencias de estado JS."""

    def __init__(self, spec, states=None, extract=None, logged=None,
                 available=None, send_results=None, enter_sends=False,
                 challenge=False):
        self.spec = spec
        self.js = bridge_base.spec_js(spec)
        self.states = list(states or [dict(OLD), dict(NEW)])
        self.extract = extract or dict(EXTRACT)
        self.logged = logged if logged is not None else dict(READY)
        self.available = set(spec.sel_input if available is None else available)
        self.send_results = list(send_results or [True])
        self.enter_sends = enter_sends
        self.challenge = challenge
        self.url = "about:blank"
        self.composer_text = ""
        self.inserts, self.keys, self.clicks, self.gotos = [], [], [], []
        self.waited_selectors = []
        self.sent = 0
        self.send_clicks = 0
        self.keyboard = FakeKeyboard(self)

    def evaluate(self, js):
        if js is self.js["JS_STATE"] or js == self.js["JS_STATE"]:
            return dict(self.states.pop(0) if len(self.states) > 1
                        else self.states[0])
        if js == self.js["JS_EXTRACT"]:
            return json.loads(json.dumps(self.extract))
        if js == self.js["JS_LOGGED"]:
            if callable(self.logged):
                return self.logged(self)
            if isinstance(self.logged, list):
                return dict(self.logged.pop(0) if len(self.logged) > 1
                            else self.logged[0])
            return dict(self.logged)
        if js == self.js["JS_CHALLENGE"]:
            return {"challenge": self.challenge, "reason": None}
        if js == self.js["JS_COMPOSER"]:
            return {"found": bool(self.available),
                    "length": len(self.composer_text.strip())}
        if js == self.js["JS_SEND"]:
            self.send_clicks += 1
            ok = self.send_results.pop(0) if len(self.send_results) > 1 \
                else self.send_results[0]
            if ok and self.composer_text:
                self.composer_text = ""
                self.sent += 1
            return bool(ok)
        if js == bridge_base.JS_DIAG:
            return {"url": self.url, "title": "fake",
                    "elements": [{"tag": "button", "cls": "send"}]}
        return False   # JS_CONTINUE, JS_CODER, overlays, new-chat

    def goto(self, url, wait_until=None):
        self.gotos.append(url)
        self.url = url

    def wait_for_selector(self, selector, timeout=None):
        self.waited_selectors.append(selector)
        if selector not in self.available:
            raise RuntimeError(f"selector timeout: {selector}")

    def locator(self, selector):
        return FakeLocator(self, selector)

    def wait_for_timeout(self, ms):
        pass

    def screenshot(self, path):
        Path(path).write_bytes(b"\x89PNG fake")


class FakeCtx:
    def __init__(self, page):
        self.pages = [page]
        self.closed = False

    def close(self):
        self.closed = True


def make_args(tmp_path, **over):
    args = SimpleNamespace(
        profile=str(tmp_path / ".profile"), out_dir=str(tmp_path / "out"),
        prompt="Gere `app.py` com x = 42.", prompt_file=None,
        followup_file=None, chat_url=None, new_chat=True, dry_run=False,
        login=False, split=True, overwrite=True, headless=False, json=True,
        preview=0, settle=0.0, timeout=5, login_timeout=0,
        captcha_timeout=0, login_grace=0.05, max_continues=0, round=1,
        poll_interval=0.01, send_retry_backoff=0.0)
    for key, value in over.items():
        setattr(args, key, value)
    return args


def run_bridge(name, tmp_path, page=None, **arg_over):
    module = importlib.import_module(f"{name}_bridge")
    args = make_args(tmp_path, **arg_over)
    page = page or FakePage(module.SPEC)

    def factory(bridge):
        bridge.spec = dataclasses.replace(bridge.spec, settle_min=0.0)
        return FakeCtx(page), page

    code = module.Bridge(args).run(page_factory=factory)
    return code, page, args


def read_meta(args):
    return json.loads((Path(args.out_dir) / "meta.json").read_text("utf-8"))


# ---------------------------------------------------------- base comum

@pytest.mark.parametrize("name", NAMES)
def test_ponte_fina_e_spec(name):
    source = (ROOT / "pipeline" / f"{name}_bridge.py").read_text("utf-8")
    assert len(source.splitlines()) <= 80
    module = importlib.import_module(f"{name}_bridge")
    assert module.SPEC.name == name
    assert module.SEL_INPUT == module.SPEC.sel_input
    assert isinstance(module.SEL_INPUT, tuple)     # ordenado, nao uniao CSS
    assert module.Bridge.__bases__[0] is bridge_base.Bridge


def test_login_honesto_sem_hasinput():
    for name in ["claude", "copilot", "huggingchat", "mistral", "zai"]:
        module = importlib.import_module(f"{name}_bridge")
        assert "|| hasInput" not in module.JS_LOGGED, name
        assert "onCopilot" not in module.JS_LOGGED, name
        assert "logged: hasAvatar" in module.JS_LOGGED, name


def test_qwen_sem_regex_no_corpo_e_genericas_sem_atributo_chatgpt():
    qwen = importlib.import_module("qwen_bridge")
    assert "test(document.body" not in qwen.JS_LOGGED
    for name in ["huggingchat", "mistral", "zai"]:
        module = importlib.import_module(f"{name}_bridge")
        joined = " ".join(module.SPEC.response_selectors
                          + module.SPEC.user_selectors)
        assert "data-message-author-role" not in joined, name


def test_complete_nao_tautologico_e_overlay_zai_ancorado():
    for name in NAMES:
        module = importlib.import_module(f"{name}_bridge")
        assert "nodes.length>0||pres.length>0" not in module.JS_STATE, name
        assert "complete: (nodes.length" not in module.JS_STATE, name
    assert "dismiss|×|✕|x)$" in bridge_base.JS_DISMISS_OVERLAYS
    assert "|x/" not in bridge_base.JS_DISMISS_OVERLAYS


def test_setup_registra_10_pontes():
    spec = importlib.util.spec_from_file_location("forge_setup", ROOT / "setup.py")
    setup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(setup)
    assert sorted(setup.BRIDGES) == sorted(NAMES)
    for filename in setup.BRIDGES.values():
        assert (ROOT / "pipeline" / filename).is_file()


# --------------------------------------------------- cenarios run() fake

@pytest.mark.parametrize("name", NAMES)
def test_run_resume_captura_resposta_nova(name, tmp_path):
    code, page, args = run_bridge(name, tmp_path)
    assert code == 0
    meta = read_meta(args)
    assert meta["provider"] == name
    assert (Path(args.out_dir) / "app.py").read_text("utf-8") == "# app.py\nx = 42\n"
    tel = meta["telemetry"]
    assert tel["provider"] == name and tel["round"] == 1
    assert tel["approved"] is None and tel["chars_estimated"] > 0
    assert page.sent == 1 and len(page.inserts) == 1


def test_run_so_resposta_antiga_timeout_exit3(tmp_path):
    module = importlib.import_module("gemini_bridge")
    page = FakePage(module.SPEC, states=[dict(OLD)])
    code, _, args = run_bridge("gemini", tmp_path, page, timeout=1)
    assert code == 3
    diags = list((Path(args.out_dir) / "diagnostics").glob("*.json"))
    assert diags and list((Path(args.out_dir) / "diagnostics").glob("*.png"))


def test_run_deslogado_exit2_com_diagnostico(tmp_path):
    module = importlib.import_module("claude_bridge")
    page = FakePage(module.SPEC, logged=dict(SIGNED_OUT))
    code, _, args = run_bridge("claude", tmp_path, page)
    assert code == 2
    diag = next((Path(args.out_dir) / "diagnostics").glob("*login_failed*.json"))
    payload = json.loads(diag.read_text("utf-8"))
    assert payload["logged"]["logged"] is False
    assert "USER_CODE" not in diag.read_text("utf-8")


def test_run_rate_limit_durante_espera_exit7(tmp_path):
    module = importlib.import_module("mistral_bridge")
    err = {**NEW, "error_kind": "rate_limit",
           "error_text": "Rate limit reached. Try again later."}
    page = FakePage(module.SPEC, states=[dict(OLD), dict(err), dict(err)])
    code, _, args = run_bridge("mistral", tmp_path, page)
    assert code == 7
    assert list((Path(args.out_dir) / "diagnostics").glob("*rate_limit*.json"))


def test_run_sessao_expirada_durante_espera_exit10(tmp_path):
    module = importlib.import_module("zai_bridge")
    streaming = {**NEW, "streaming": True, "complete": False}
    logged_seq = [dict(READY)] + [dict(SIGNED_OUT)] * 10
    page = FakePage(module.SPEC, states=[dict(OLD), dict(streaming)],
                    logged=logged_seq)
    code, _, _ = run_bridge("zai", tmp_path, page)
    assert code == 10


def test_run_zero_blocos_exit8(tmp_path):
    module = importlib.import_module("kimi_bridge")
    page = FakePage(module.SPEC, extract={
        "text": "Nao consegui gerar o arquivo.", "blocks": [],
        "url": "https://example.invalid/c/1"})
    code, _, args = run_bridge("kimi", tmp_path, page)
    assert code == 8
    assert read_meta(args)["warning"] == "no_code_blocks"


def test_run_seletor_nao_achado_exit9(tmp_path):
    module = importlib.import_module("copilot_bridge")
    page = FakePage(module.SPEC, available=set())
    code, _, args = run_bridge("copilot", tmp_path, page)
    assert code == 9
    assert list((Path(args.out_dir) / "diagnostics")
                .glob("*selector_not_found*.json"))


def test_seletores_tentados_em_ordem(tmp_path):
    module = importlib.import_module("huggingchat_bridge")
    second = module.SPEC.sel_input[1]
    page = FakePage(module.SPEC, available={second})
    code, page, _ = run_bridge("huggingchat", tmp_path, page)
    assert code == 0
    assert page.waited_selectors[:2] == list(module.SPEC.sel_input[:2])
    assert page.clicks[0] == second


def test_retry_unico_envio_nao_confirmado_depois_ok(tmp_path):
    module = importlib.import_module("deepseek_bridge")
    page = FakePage(module.SPEC, states=[dict(OLD)],
                    send_results=[False, True])
    # apos o retry o estado vira NEW via sequencia esgotada->repete OLD;
    # usa estados com NEW no fim para a espera concluir
    page.states = [dict(OLD)] * 20 + [dict(NEW)]
    code, page, _ = run_bridge("deepseek", tmp_path, page)
    assert code == 0
    assert page.send_clicks == 2
    assert len(page.inserts) == 1          # nunca reinsere o prompt


def test_envio_nao_confirmado_exit11(tmp_path):
    module = importlib.import_module("qwen_bridge")
    page = FakePage(module.SPEC, states=[dict(OLD)], send_results=[False])
    code, page, args = run_bridge("qwen", tmp_path, page)
    assert code == 11
    assert page.send_clicks == 2           # tentativa + 1 retry, so
    assert len(page.inserts) == 1
    assert list((Path(args.out_dir) / "diagnostics")
                .glob("*send_not_confirmed*.json"))


def test_nunca_reenvia_apos_resposta_iniciada(tmp_path):
    module = importlib.import_module("chatgpt_bridge")
    page = FakePage(module.SPEC,
                    states=[dict(OLD), {**NEW, "streaming": True},
                            dict(NEW)],
                    send_results=[False])
    code, page, _ = run_bridge("chatgpt", tmp_path, page)
    assert code == 0
    assert page.send_clicks == 1


def test_renavega_ao_chat_url_apos_login(tmp_path):
    module = importlib.import_module("gemini_bridge")
    calls = {"n": 0}

    def logged(page):
        calls["n"] += 1
        if calls["n"] <= 3:
            page.url = "https://accounts.example.invalid/login"
            return dict(SIGNED_OUT)
        return dict(READY)

    page = FakePage(module.SPEC, logged=logged)
    code, page, _ = run_bridge(
        "gemini", tmp_path, page, new_chat=False,
        chat_url="https://example.invalid/c/9", login_timeout=5)
    assert code == 0
    assert page.gotos.count("https://example.invalid/c/9") >= 2


def test_dry_run_pronto_e_deslogado(tmp_path):
    code, _, _ = run_bridge("gemini", tmp_path, dry_run=True)
    assert code == 0
    module = importlib.import_module("gemini_bridge")
    page = FakePage(module.SPEC, logged=dict(SIGNED_OUT))
    code, _, _ = run_bridge("gemini", tmp_path / "b", page, dry_run=True)
    assert code == 2


# ------------------------------------------------------------- wait_done

def fake_clock(monkeypatch):
    clock = {"t": 1000.0}

    def tick():
        clock["t"] += 1.0
        return clock["t"]

    monkeypatch.setattr(bridge_base, "time",
                        SimpleNamespace(time=tick, sleep=lambda *_: None))


def direct_bridge(name, tmp_path, states, baseline=None):
    module = importlib.import_module(f"{name}_bridge")
    bridge = module.Bridge(make_args(tmp_path, timeout=10000))
    bridge.spec = dataclasses.replace(bridge.spec, settle_min=0.0)
    bridge._baseline = baseline or {**OLD, "error_text": ""}
    return bridge, FakePage(module.SPEC, states=states)


def test_wait_done_pausa_thinking_nao_conclui_cedo(tmp_path):
    thinking = {**NEW, "thinking": True, "streaming": False,
                "length": 10, "complete": False}
    bridge, page = direct_bridge(
        "claude", tmp_path, [dict(thinking), dict(thinking), dict(NEW)])
    state = bridge._wait_done(page)
    assert state["ok"] is True and state["length"] == NEW["length"]


def test_wait_done_marker_ausente_warning(tmp_path, monkeypatch):
    fake_clock(monkeypatch)
    no_marker = {**NEW, "complete": False}
    bridge, page = direct_bridge("claude", tmp_path, [dict(no_marker)])
    state = bridge._wait_done(page)
    assert state["ok"] is True
    assert state["warning"] == "accepted_without_complete_marker"


def test_wait_done_footer_qwen(tmp_path, monkeypatch):
    fake_clock(monkeypatch)
    bridge, page = direct_bridge("qwen", tmp_path, [dict(NEW)])
    assert bridge._wait_done(page)["ok"] is True
    sem_rodape = {**NEW, "footers": 1}      # igual ao baseline
    bridge, page = direct_bridge("qwen", tmp_path, [dict(sem_rodape)])
    state = bridge._wait_done(page)
    assert state["warning"] == "accepted_without_complete_marker"


# ------------------------------------------------------- JS nas fixtures

def run_js_fixture(name, scenario):
    module = importlib.import_module(f"{name}_bridge")
    jobs = {"state": module.JS_STATE, "extract": module.JS_EXTRACT,
            "logged": module.JS_LOGGED, "challenge": module.JS_CHALLENGE,
            "composer": module.JS_COMPOSER}
    proc = subprocess.run(
        ["node", str(ROOT / "tests" / "dom_harness.js"),
         str(ROOT / "examples" / "fixtures" / f"fake_{name}.html"), scenario],
        input=json.dumps(jobs), capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="node ausente")
@pytest.mark.parametrize("name", NAMES)
def test_js_fixture_logado_extrai_ultimo_turno(name):
    out = run_js_fixture(name, "logged")
    assert out["logged"]["logged"] is True
    assert out["logged"]["hasInput"] is True
    assert out["state"]["count"] == 2
    assert out["state"]["complete"] is True
    assert out["state"]["error_kind"] is None
    extract = out["extract"]
    assert "USER_CODE_NAO_CAPTURAR" not in extract["text"]
    assert "Thinking interno" not in extract["text"]
    assert "antiga" not in extract["text"].lower()
    assert extract["blocks"], name
    assert "x = 42" in extract["blocks"][0]["code"]
    assert out["composer"]["found"] is True
    assert out["challenge"]["challenge"] is False


@pytest.mark.skipif(shutil.which("node") is None, reason="node ausente")
@pytest.mark.parametrize("name", NAMES)
def test_js_fixture_deslogado_input_nao_basta(name):
    out = run_js_fixture(name, "logged-out")
    assert out["logged"]["hasInput"] is True       # composer visivel...
    assert out["logged"]["logged"] is False        # ...mas nao e login
    assert out["logged"]["hasSignIn"] is True


@pytest.mark.skipif(shutil.which("node") is None, reason="node ausente")
@pytest.mark.parametrize("name", ["gemini", "claude", "zai"])
def test_js_fixture_rate_limit(name):
    out = run_js_fixture(name, "rate-limit")
    assert out["state"]["error_kind"] == "rate_limit"


# ---------------------------------------------------- loop / economia

def test_loop_timeout_subprocess_ponte(tmp_path, monkeypatch):
    import loop as forge_loop
    spec = tmp_path / "spec.md"
    spec.write_text("spec", encoding="utf-8")
    tests = tmp_path / "test_x.py"
    tests.write_text("def test_x():\n    assert True\n", encoding="utf-8")

    def boom(*a, **kw):
        assert kw["timeout"] > 0
        raise subprocess.TimeoutExpired(cmd="bridge", timeout=kw["timeout"])

    monkeypatch.setattr(forge_loop.subprocess, "run", boom)
    code = forge_loop.main([
        "--spec", str(spec), "--tests", str(tests),
        "--out", str(tmp_path / "out"), "--logs", str(tmp_path / "logs"),
        "--bridge-timeout", "7"])
    assert code == 124


def test_loop_marca_aprovacao_na_telemetria(tmp_path):
    import loop as forge_loop
    out = tmp_path / "out"
    out.mkdir()
    (out / "meta.json").write_text(json.dumps(
        {"provider": "gemini", "telemetry": {"provider": "gemini"}}),
        encoding="utf-8")
    forge_loop._mark_approved(out, True, 2)
    meta = json.loads((out / "meta.json").read_text("utf-8"))
    assert meta["telemetry"]["approved"] is True
    assert meta["telemetry"]["round"] == 2


def test_economia_chat_sem_baseline_api(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "economia_chat", ROOT / "scripts" / "economia_chat.py")
    eco = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(eco)
    metas = [
        {"provider": "gemini", "telemetry": {
            "provider": "gemini", "round": 2, "wall_time_s": 30,
            "chars_estimated": 5000, "approved": True}},
        {"provider": "gemini", "warning": "x", "telemetry": {
            "provider": "gemini", "round": 1, "wall_time_s": 10,
            "chars_estimated": 3000, "approved": False}},
    ]
    report = eco.summarize(metas)
    assert "nao pagar token" in report["premissa"]
    row = report["providers"][0]
    assert row["rodadas"] == 3 and row["taxa_aprovacao"] == 0.5
    assert row["tempo_parede_s"] == 40.0
