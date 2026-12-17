"""Testes das vitorias rapidas A1-A3 (analise de 13/12/2026).

A1 exemplo offline de ponta a ponta; A2 preflight/corpus religados com
warning alto; A3 baseline pre-envio, warning no meta.json e exit != 0
para erro/rate-limit/sem-codigo. Nenhum site vivo e acessado.
"""

import importlib
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import bridge_base
import bridge_common
import forge
import pytest

ROOT = Path(__file__).resolve().parents[1]
BRIDGE_NAMES = [
    "chatgpt", "claude", "copilot", "deepseek", "gemini",
    "huggingchat", "kimi", "mistral", "qwen", "zai",
]


# --------------------------------------------------------------------- A1

def test_fake_bridge_aceita_flags_do_loop(tmp_path):
    proc = subprocess.run(
        [sys.executable, str(ROOT / "examples" / "fake_bridge.py"),
         "--prompt-file", str(ROOT / "examples" / "spec.md"),
         "--out-dir", str(tmp_path), "--split", "--overwrite", "--json",
         "--settle", "3.0", "--timeout", "300", "--new-chat"],
        capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    meta = json.loads(proc.stdout)
    assert meta["blocks"] == 1
    assert Path(meta["files"][0]).is_file()


def test_exemplo_e2e_offline(tmp_path):
    out, logs = tmp_path / "out", tmp_path / "logs"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "pipeline" / "forge.py"),
         str(ROOT / "examples" / "spec.md"),
         "--tests", str(ROOT / "examples" / "test_calc.py"),
         "--bridge", str(ROOT / "examples" / "fake_bridge.py"),
         "--out", str(out), "--logs", str(logs)],
        capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    result = json.loads(proc.stdout)
    assert result["status"] == "ok"
    assert result["score"] is not None and result["score"] >= 5
    assert (out / "calc.py").is_file()
    # Rodada 1 quebra, rodada 2 corrige: o ciclo completo rodou offline.
    assert (out / "round_1").is_dir() and (out / "round_2").is_dir()


# --------------------------------------------------------------------- A2

def test_preflight_encontra_tools_spec_check():
    spec = (ROOT / "examples" / "spec.md").read_text(encoding="utf-8")
    r = forge.preflight(spec)
    assert r["skipped"] is False
    assert r["score"] is not None and r["score"] >= 5
    assert r["ok"] is True


def test_preflight_caminho_explicito_quebrado_falha_com_warning(tmp_path):
    r = forge.preflight("qualquer", spec_check_path=tmp_path / "nada.py")
    assert r["ok"] is False
    assert r["skipped"] is True
    assert "PULADO" in r["warning"]


def test_context_snippets_encontra_tools_corpus_query(tmp_path):
    idx = tmp_path / "idx.json"
    idx.write_text(json.dumps({
        "chunks": [{"path": "a.md", "index": 0, "start_line": 1,
                    "end_line": 1, "text": "alpha beta", "tokens": 3}],
        "summary": {"files": 1, "chunks": 1, "tokens": 3},
    }), encoding="utf-8")
    r = forge.context_snippets(idx, "alpha")
    assert r["skipped"] is False
    assert r["tokens"] == 3


def test_context_snippets_corpus_ausente_avisa(tmp_path):
    idx = tmp_path / "idx.json"
    idx.write_text(json.dumps({"chunks": [], "summary": {}}), encoding="utf-8")
    r = forge.context_snippets(idx, "alpha",
                               corpus_path=tmp_path / "nada.py")
    assert r["skipped"] is True
    assert "PULADO" in r["warning"]


def test_run_contexto_incompleto_avisa(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text("ESPECIFICACAO", encoding="utf-8")
    r = forge.run(spec, tmp_path / "t.py", tmp_path / "out",
                  tmp_path / "logs",
                  checker=lambda text: {"score": 7, "issues": []},
                  dry_run=True, context_index=tmp_path / "idx.json")
    assert r["status"] == "dry-run"
    assert any("contexto PULADO" in w for w in r["warnings"])


# --------------------------------------------------------------------- A3

BASE = {"count": 1, "length": 100, "footers": 0, "streaming": False}


@pytest.mark.parametrize("state,streaming,expected", [
    ({"count": 1, "length": 100, "footers": 0}, False, False),   # antiga
    ({"count": 2, "length": 40, "footers": 0}, False, True),     # no novo
    ({"count": 1, "length": 100, "footers": 1}, False, True),    # rodape
    ({"count": 1, "length": 140, "footers": 0}, False, True),    # mesmo no
    ({"count": 1, "length": 100, "footers": 0}, True, True),     # streaming
    ({"count": 0, "length": 0, "footers": 0}, False, False),     # nada
])
def test_state_changed(state, streaming, expected):
    assert bridge_common.state_changed(BASE, state, streaming) is expected


def test_state_changed_sem_baseline_legado():
    assert bridge_common.state_changed(None, {"count": 1, "length": 5}) is True
    assert bridge_common.state_changed(None, {"count": 0, "length": 0}) is False


def test_capture_baseline_falha_retorna_none():
    class Page:
        def evaluate(self, js):
            raise RuntimeError("dom quebrado")
    assert bridge_common.capture_baseline(Page(), "() => ({})") is None


@pytest.mark.parametrize("text,files,split,warning,code", [
    ("Rate limit reached. Try again later.", 0, True,
     "provider_error_or_rate_limit", 7),
    ("Algo deu errado. Tente novamente mais tarde.", 0, True,
     "provider_error_or_rate_limit", 7),
    ("Resposta sem codigo nenhum.", 0, True, "no_code_blocks", 8),
    ("Resposta so texto, legitima.", 0, False, None, 0),
    ("Codigo que trata rate limit.", 1, True, None, 0),
])
def test_classify_response(text, files, split, warning, code):
    assert bridge_common.classify_response(text, files, split) == (warning, code)


class FakePage:
    """Pagina fake: devolve estados JS_STATE em sequencia, repete o ultimo."""

    def __init__(self, module, states):
        self.module = module
        self.states = list(states)
        self.url = "https://example.invalid/chat"

    def evaluate(self, js):
        if js is self.module.JS_STATE:
            if len(self.states) > 1:
                return self.states.pop(0)
            return self.states[0]
        return False  # JS_CONTINUE e demais

    def wait_for_timeout(self, ms):
        pass


def make_bridge(module, tmp_path, timeout=30):
    args = SimpleNamespace(
        profile=str(tmp_path / ".profile"), out_dir=str(tmp_path / "out"),
        settle=0.0, timeout=timeout, max_continues=0,
        split=True, overwrite=True, json=True, preview=0)
    bridge = module.Bridge(args)
    bridge._baseline = dict(BASE)
    return bridge


def fake_clock(monkeypatch, module):
    clock = {"t": 1000.0}

    def tick():
        clock["t"] += 1.0
        return clock["t"]

    # Fase das pontes: a logica vive em bridge_base; o relogio fake
    # precisa ser injetado la (antes era em cada *_bridge.py copiado).
    monkeypatch.setattr(bridge_base, "time",
                        SimpleNamespace(time=tick, sleep=lambda *_: None))


OLD = {"count": 1, "length": 100, "streaming": False,
       "complete": True, "footers": 0}
NEW = {"count": 2, "length": 40, "streaming": False,
       "complete": True, "footers": 1}


@pytest.mark.parametrize("name", ["gemini", "deepseek", "qwen", "chatgpt"])
def test_wait_done_ignora_resposta_anterior_e_aceita_nova(
        name, tmp_path, monkeypatch):
    module = importlib.import_module(f"{name}_bridge")
    fake_clock(monkeypatch, module)
    bridge = make_bridge(module, tmp_path)
    page = FakePage(module, [dict(OLD), dict(OLD), dict(NEW), dict(NEW)])
    state = bridge._wait_done(page)
    assert state["ok"] is True
    assert state["length"] == NEW["length"]


@pytest.mark.parametrize("name", ["gemini", "deepseek", "qwen"])
def test_wait_done_so_resposta_antiga_da_timeout(name, tmp_path, monkeypatch):
    module = importlib.import_module(f"{name}_bridge")
    fake_clock(monkeypatch, module)
    bridge = make_bridge(module, tmp_path, timeout=5)
    page = FakePage(module, [dict(OLD)])
    state = bridge._wait_done(page)
    assert state["ok"] is False
    assert state["reason"] == "timeout"


@pytest.mark.parametrize("name", BRIDGE_NAMES)
def test_todas_bridges_tem_baseline_e_warning(name):
    # Fase das pontes: baseline/warning/classificacao vivem UMA vez em
    # bridge_base.py; cada *_bridge.py fino so declara o ProviderSpec.
    base = (ROOT / "pipeline" / "bridge_base.py").read_text(encoding="utf-8")
    assert 'capture_baseline(page, self.js["JS_STATE"])' in base
    assert "state_changed(baseline, st, saw_streaming)" in base
    assert 'warning=state.get("warning")' in base
    assert "classify_response(" in base
    module = importlib.import_module(f"{name}_bridge")
    assert hasattr(module, "Bridge")
    assert module.SPEC.name == name


def test_persist_rate_limit_exit7_e_warning_no_meta(tmp_path):
    module = importlib.import_module("gemini_bridge")
    bridge = make_bridge(module, tmp_path)
    data = {"text": "Rate limit reached. Try again later.",
            "blocks": [], "url": "https://example.invalid/c/1"}
    report = bridge._persist(data, "prompt", 1.0)
    assert report["exit_code"] == 7
    meta = json.loads((bridge.out_dir / "meta.json").read_text(
        encoding="utf-8"))
    assert meta["warning"] == "provider_error_or_rate_limit"


def test_persist_sem_codigo_split_exit8(tmp_path):
    module = importlib.import_module("gemini_bridge")
    bridge = make_bridge(module, tmp_path)
    data = {"text": "Nao consegui gerar o arquivo pedido.",
            "blocks": [], "url": "https://example.invalid/c/1"}
    report = bridge._persist(data, "prompt", 1.0)
    assert report["exit_code"] == 8
    meta = json.loads((bridge.out_dir / "meta.json").read_text(
        encoding="utf-8"))
    assert meta["warning"] == "no_code_blocks"


def test_persist_warning_da_captura_vai_ao_meta(tmp_path):
    module = importlib.import_module("deepseek_bridge")
    bridge = make_bridge(module, tmp_path)
    data = {"text": "```python\n# app.py\nx = 1\n```",
            "blocks": [{"index": 0, "lang": "python",
                        "code": "# app.py\nx = 1\n"}],
            "url": "https://example.invalid/c/1"}
    report = bridge._persist(data, "prompt", 1.0,
                             warning="accepted_without_complete_marker")
    assert report["exit_code"] == 0
    meta = json.loads((bridge.out_dir / "meta.json").read_text(
        encoding="utf-8"))
    assert meta["warning"] == "accepted_without_complete_marker"
    assert "exit_code" not in meta
