import json
import subprocess
import sys
from pathlib import Path

import forge
from forge import (CONTEXT_HEADER, build_prompt, context_snippets, preflight,
                   resolve_resume, run)


class FakeCorpus:
    @staticmethod
    def query(index, terms, top=3, budget=1200):
        return {
            "results": [{"path": "a.md", "start_line": 1, "end_line": 2,
                         "score": 1, "tokens": 5, "text": "alpha beta"}],
            "summary": {"matches": 1, "returned": 1, "tokens": 5},
        }

GOOD_SPEC = (
    "Escreva o arquivo app.py. Implemente uma funcao que retorne "
    "{'total': int, 'erros': list}. "
    "Trate ValueError para entrada inválida. "
    "Use apenas biblioteca padrão, sem dependencias. "
    "CLI: python app.py CAMINHO. "
    + ("texto descritivo " * 25)
)

FAKE_LOOP_OK = """import argparse, sys
from pathlib import Path
p = argparse.ArgumentParser()
p.add_argument('--spec'); p.add_argument('--tests'); p.add_argument('--out')
p.add_argument('--logs'); p.add_argument('--rounds')
a = p.parse_args()
Path(a.out, 'loop_called.txt').write_text(Path(a.spec).read_text(encoding='utf-8'), encoding='utf-8')
sys.exit(0)
"""

FAKE_LOOP_FAIL = FAKE_LOOP_OK.replace("sys.exit(0)", "sys.exit(7)")

FAKE_LOOP_ARGS = """import json, sys, pathlib
out = sys.argv[sys.argv.index('--out') + 1]
p = pathlib.Path(out) / 'args.json'
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(json.dumps(sys.argv[1:]), encoding='utf-8')
"""


def checker_ok(text):
    return {"score": 7, "issues": []}


def checker_bad(text):
    return {"score": 2, "issues": ["sem CLI"]}


def write_loop(tmp, body):
    p = tmp / "fake_loop.py"
    p.write_text(body, encoding="utf-8")
    return p


def test_build_prompt_adiciona_regra():
    out = build_prompt("ESPECIFICACAO")
    assert out.startswith("ESPECIFICACAO\n\n")
    assert "ruff check" in out
    assert "Imports ordenados" in out
    assert out.endswith("\n\n")


def test_build_prompt_idempotente():
    texto = "ESPECIFICACAO com ruff check"
    assert build_prompt(texto) == texto


def test_preflight_aprova():
    r = preflight("qualquer", checker=checker_ok)
    assert r == {"ok": True, "score": 7, "issues": [], "skipped": False}


def test_preflight_reprova():
    r = preflight("qualquer", checker=checker_bad)
    assert r["ok"] is False
    assert r["issues"] == ["sem CLI"]


def test_preflight_sem_checker():
    r = preflight("qualquer")
    assert isinstance(r["skipped"], bool)
    assert "ok" in r


def test_run_rejeitado_nao_chama_loop(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text("ruim", encoding="utf-8")
    loop = write_loop(tmp_path, FAKE_LOOP_OK)
    r = run(spec, tmp_path / "t.py", tmp_path / "out", tmp_path / "logs",
            loop=loop, checker=checker_bad)
    assert r["status"] == "rejected"
    assert not (tmp_path / "out" / "loop_called.txt").exists()


def test_run_chama_loop_com_prompt_aumentado(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text("ESPECIFICACAO", encoding="utf-8")
    loop = write_loop(tmp_path, FAKE_LOOP_OK)
    r = run(spec, tmp_path / "t.py", tmp_path / "out", tmp_path / "logs",
            loop=loop, checker=checker_ok)
    assert r["status"] == "ok"
    assert "ruff check" in (tmp_path / "out" / "loop_called.txt").read_text(encoding="utf-8")


def test_run_falha_no_loop(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text("ESPECIFICACAO", encoding="utf-8")
    loop = write_loop(tmp_path, FAKE_LOOP_FAIL)
    r = run(spec, tmp_path / "t.py", tmp_path / "out", tmp_path / "logs",
            loop=loop, checker=checker_ok)
    assert r["status"] == "failed"
    assert r["exit"] == 7


def test_run_dry_run(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text("ESPECIFICACAO", encoding="utf-8")
    r = run(spec, tmp_path / "t.py", tmp_path / "out", tmp_path / "logs",
            checker=checker_ok, dry_run=True)
    assert r["status"] == "dry-run"
    assert r["prompt_chars"] > len("ESPECIFICACAO")


def test_spec_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        run(tmp_path / "nada.md", tmp_path / "t.py", tmp_path / "out",
            tmp_path / "logs", checker=checker_ok)


def test_cli_dry_run(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text(GOOD_SPEC, encoding="utf-8")
    proc = subprocess.run([sys.executable, str(Path(forge.__file__)), str(spec),
                           "--tests", str(tmp_path / "t.py"), "--dry-run"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["status"] == "dry-run"


def test_resolve_resume(tmp_path):
    (tmp_path / "meta.json").write_text(
        json.dumps({"chat_url": "https://chat.example/c/1"}), encoding="utf-8")
    assert resolve_resume(tmp_path) == "https://chat.example/c/1"


def test_resolve_resume_sem_meta(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        resolve_resume(tmp_path)


def test_resolve_resume_sem_url(tmp_path):
    import pytest
    (tmp_path / "meta.json").write_text(json.dumps({}), encoding="utf-8")
    with pytest.raises(ValueError):
        resolve_resume(tmp_path)


def test_resume_em_chatgpt_nao_forca_nova_conversa(tmp_path):
    previous = tmp_path / "anterior"
    previous.mkdir()
    (previous / "meta.json").write_text(
        json.dumps({"chat_url": "https://chatgpt.com/c/abc"}), encoding="utf-8")
    out = tmp_path / "novo"
    loop = write_loop(tmp_path, FAKE_LOOP_ARGS)
    spec = tmp_path / "spec.md"
    spec.write_text("ESPECIFICACAO", encoding="utf-8")

    r = run(spec, tmp_path / "t.py", out, tmp_path / "logs",
            loop=loop, checker=checker_ok,
            bridge="chatgpt_bridge.py", resume_from=previous)

    assert r["status"] == "ok"
    args = json.loads((out / "args.json").read_text(encoding="utf-8"))
    assert "--chat-url" in args
    assert args[args.index("--chat-url") + 1] == "https://chatgpt.com/c/abc"
    assert "--always-new-chat" not in args


def test_chatgpt_sem_resume_usa_nova_conversa(tmp_path):
    out = tmp_path / "novo2"
    loop = write_loop(tmp_path, FAKE_LOOP_ARGS)
    spec = tmp_path / "spec.md"
    spec.write_text("ESPECIFICACAO", encoding="utf-8")

    r = run(spec, tmp_path / "t.py", out, tmp_path / "logs2",
            loop=loop, checker=checker_ok, bridge="chatgpt_bridge.py")

    assert r["status"] == "ok"
    args = json.loads((out / "args.json").read_text(encoding="utf-8"))
    assert "--always-new-chat" in args


def test_context_snippets(tmp_path):
    idx = tmp_path / "idx.json"
    idx.write_text(json.dumps({"chunks": [], "summary": {"files": 1, "chunks": 0, "tokens": 0}}),
                   encoding="utf-8")
    r = context_snippets(idx, "alpha", corpus_query=FakeCorpus)
    assert r["tokens"] == 5
    assert r["results"][0]["text"] == "alpha beta"
    assert r["skipped"] is False


def test_context_indice_inexistente(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        context_snippets(tmp_path / "nada.json", "alpha", corpus_query=FakeCorpus)


def test_build_prompt_com_contexto():
    snippets = {"results": [{"path": "a.md", "start_line": 1, "end_line": 2,
                             "score": 1, "tokens": 5, "text": "alpha beta"}]}
    out = build_prompt("ESPECIFICACAO", snippets)
    assert CONTEXT_HEADER in out
    assert "alpha beta" in out
    assert "a.md:1-2" in out


def test_run_com_contexto(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text("ESPECIFICACAO", encoding="utf-8")
    idx = tmp_path / "idx.json"
    idx.write_text(json.dumps({"chunks": [], "summary": {"files": 1, "chunks": 0, "tokens": 0}}),
                   encoding="utf-8")
    loop = write_loop(tmp_path, FAKE_LOOP_OK)
    r = run(spec, tmp_path / "t.py", tmp_path / "out", tmp_path / "logs",
            loop=loop, checker=checker_ok,
            context_index=idx, context_terms="alpha", corpus_query=FakeCorpus)
    assert r["status"] == "ok"
    assert r["context_tokens"] == 5
    assert "alpha beta" in (tmp_path / "out" / "augmented_spec.md").read_text(encoding="utf-8")


def test_cli_dry_run_com_contexto(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text(GOOD_SPEC, encoding="utf-8")
    idx = tmp_path / "idx.json"
    idx.write_text(json.dumps({
        "chunks": [{"path": "a.md", "index": 0, "start_line": 1, "end_line": 1,
                    "text": "alpha beta", "tokens": 3}],
        "summary": {"files": 1, "chunks": 1, "tokens": 3},
    }), encoding="utf-8")
    corpus = Path(__file__).resolve().parents[1] / "tools" / "corpus_query.py"
    proc = subprocess.run([sys.executable, str(Path(forge.__file__)), str(spec),
                           "--tests", str(tmp_path / "t.py"), "--dry-run",
                           "--context-index", str(idx), "--context-terms", "alpha",
                           "--corpus-query", str(corpus)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["context_tokens"] == 3


def test_cli_com_loop_falso(tmp_path):
    spec = tmp_path / "spec.md"
    spec.write_text(GOOD_SPEC, encoding="utf-8")
    loop = write_loop(tmp_path, FAKE_LOOP_OK)
    proc = subprocess.run([sys.executable, str(Path(forge.__file__)), str(spec),
                           "--tests", str(tmp_path / "t.py"),
                           "--out", str(tmp_path / "out"),
                           "--logs", str(tmp_path / "logs"),
                           "--loop", str(loop)],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["status"] == "ok"
    assert (tmp_path / "out" / "loop_called.txt").exists()
