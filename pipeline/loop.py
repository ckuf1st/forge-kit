#!/usr/bin/env python3
"""
loop.py — orquestrador do ciclo: spec -> Gemini (chat web) -> pytest -> revisao.

Regra de ouro: o codigo gerado NUNCA e impresso. O stdout mostra apenas
contagens e caminhos. Isso mantem o custo de contexto em algumas centenas
de tokens por iteracao, independente do tamanho do programa.

    python loop.py --spec prompts/spec.md --tests tests --rounds 3
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
BRIDGE = Path(os.environ.get("GEMINI_BRIDGE", str(HERE / "gemini_bridge.py")))
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _tail(text: str, limit: int) -> str:
    """Corta o log pela cauda: o erro util do pytest esta no fim."""
    clean = ANSI.sub("", text).strip()
    if len(clean) <= limit:
        return clean
    return "...[truncado]...\n" + clean[-limit:]


def _counts(output: str) -> str:
    m = re.search(r"(\d+) failed.*?(\d+) passed", output)
    if m:
        return f"{m.group(1)} failed, {m.group(2)} passed"
    m = re.search(r"(\d+) failed", output)
    if m:
        return f"{m.group(1)} failed"
    m = re.search(r"(\d+) passed", output)
    if m:
        return f"{m.group(1)} passed"
    m = re.search(r"(\d+) error", output)
    if m:
        return f"{m.group(1)} error"
    return "sem sumario"


def bridge_cmd(args, round_no: int, chat_url: str | None, err_file: Path | None) -> list[str]:
    bridge = Path(args.bridge) if getattr(args, "bridge", None) else BRIDGE
    cmd = [
        sys.executable, str(bridge),
        "--prompt-file", str(Path(args.spec).resolve()),
        "--out-dir", str(Path(args.out).resolve()),
        "--split",
        "--overwrite",
        "--json",
        "--settle", str(args.settle),
        "--timeout", str(args.timeout),
        "--round", str(round_no),
    ]
    target = chat_url or args.chat_url
    if getattr(args, "always_new_chat", False) or not target:
        cmd.append("--new-chat")
    else:
        cmd += ["--chat-url", target]
    if err_file is not None:
        cmd += ["--followup-file", str(err_file)]
    return cmd


def run_lint(files: list[str], fix: bool = False) -> tuple[int | None, str]:
    """Ruff nos arquivos gerados. None = indisponivel (nao bloqueia)."""
    py_files = [f for f in files if f.lower().endswith(".py") and Path(f).is_file()]
    if not py_files:
        return None, ""
    probe = subprocess.run([sys.executable, "-m", "ruff", "--version"],
                           capture_output=True, text=True)
    if probe.returncode != 0:
        return None, ""
    cmd = [sys.executable, "-m", "ruff", "check"]
    if fix:
        cmd.append("--fix")
    cmd += [*py_files, "--output-format", "concise"]
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def resolve_lint(files: list[str]) -> tuple[int | None, str, int]:
    """Aplica --fix antes de considerar falha. Retorna (codigo, resto, correcoes)."""
    code, out = run_lint(files)
    if code in (0, None):
        return code, out, 0
    fixes = len([ln for ln in out.splitlines() if "[*]" in ln])
    run_lint(files, fix=True)
    after_code, after_out = run_lint(files)
    if after_code == 0:
        return 0, "", fixes
    if after_code is None:
        return None, after_out, fixes
    return after_code, after_out, fixes




def _expected_module_names(spec_path: str, tests_path: str) -> list[str]:
    names: list[str] = []
    try:
        spec = Path(spec_path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        spec = ""
    for m in re.finditer(r"`([A-Za-z0-9_./\\-]+\.py)`", spec):
        n = Path(m.group(1)).stem
        if n and n not in names:
            names.append(n)
    for m in re.finditer(r"^#\s*([A-Za-z0-9_./\\-]+\.py)\s*$", spec, re.M):
        n = Path(m.group(1)).stem
        if n and n not in names:
            names.append(n)
    tests_dir = Path(tests_path)
    test_files = [tests_dir] if tests_dir.is_file() else list(tests_dir.rglob("test_*.py"))
    for tf in test_files:
        try:
            t = tf.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in re.finditer(r"^\s*(?:from|import)\s+([A-Za-z_][A-Za-z0-9_]*)", t, re.M):
            n = m.group(1)
            if n not in names and n not in {"pytest", "sys", "os", "json", "pathlib", "subprocess", "re"}:
                names.append(n)
    return names


def recover_expected_files(out_dir: Path, files: list[str], spec_path: str, tests_path: str) -> list[str]:
    """Fallback: se o arquivo esperado nao foi salvo, tenta recuperar de block_*."""
    expected = _expected_module_names(spec_path, tests_path)
    if not expected:
        return files
    existing = {Path(f).name for f in files if Path(f).is_file()}
    missing = [n for n in expected if f"{n}.py" not in existing]
    if not missing:
        return files
    candidates = []
    for pth in sorted(out_dir.glob("block_*.*")):
        if pth.suffix.lower() not in (".py", ".txt"):
            continue
        try:
            txt = pth.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        pyish = int(bool(re.search(r"^\s*(def|class|import|from)\s", txt, re.M)))
        candidates.append((pyish, len(txt), pth, txt))
    if not candidates:
        return files
    candidates.sort(reverse=True)
    new_files = list(files)
    for mod in missing:
        target = out_dir / f"{mod}.py"
        if target.exists():
            continue
        pick = None
        for c in candidates:
            if c[2].exists():
                pick = c
                break
        if pick is None:
            continue
        _, _, src, txt = pick
        target.write_text(txt, encoding="utf-8")
        new_files.append(str(target))
        print(f"  recuperado: {src.name} -> {target.name}")
        candidates = [c for c in candidates if c[2] != src]
    meta_path = out_dir / "meta.json"
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            meta["files"] = new_files
            meta["recovered"] = True
            meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    return new_files
def snapshot_round(files: list[str], out_dir: Path, round_no: int) -> str:
    """Congela a versao final da rodada e devolve o hash do conteudo."""
    snap = out_dir / f"round_{round_no}"
    snap.mkdir(exist_ok=True)
    parts = []
    for f in files:
        fp = Path(f)
        if fp.is_file():
            shutil.copy2(fp, snap / fp.name)
            parts.append(fp.read_bytes())
    return hashlib.sha256(b"\x00".join(parts)).hexdigest() if parts else ""


# Barreira estatica: bloqueia apenas execucao de processo, rede e avaliacao
# dinamica. Deletar arquivos e normal nesta pipeline (media_dedup, apply_link_fix),
# entao .unlink()/.write_text() nao sao bloqueados.
FORBIDDEN_IMPORTS = {
    "subprocess", "socket", "requests", "urllib", "ctypes", "webbrowser",
    "smtplib", "ftplib", "telnetlib", "multiprocessing", "http.client",
}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__"}
FORBIDDEN_ATTRS = {"system", "Popen", "check_output", "run", "kill", "rmtree"}


def security_scan(files: list[str]) -> tuple[int, str]:
    """Varre AST dos arquivos gerados. Retorna (quantidade, mensagens)."""
    findings: list[str] = []
    for name in files:
        path = Path(name)
        if not path.is_file() or path.suffix.lower() != ".py":
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, SyntaxError) as exc:
            findings.append(f"{path}: nao foi possivel analisar ({exc})")
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root in FORBIDDEN_IMPORTS or alias.name in FORBIDDEN_IMPORTS:
                        findings.append(f"{path}:{node.lineno}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".")[0]
                if root in FORBIDDEN_IMPORTS or node.module in FORBIDDEN_IMPORTS:
                    findings.append(f"{path}:{node.lineno}: from {node.module} import ...")
            elif isinstance(node, ast.Call):
                fn = node.func
                if isinstance(fn, ast.Name) and fn.id in FORBIDDEN_CALLS:
                    findings.append(f"{path}:{node.lineno}: chamada {fn.id}()")
                elif isinstance(fn, ast.Attribute) and fn.attr in FORBIDDEN_ATTRS:
                    findings.append(f"{path}:{node.lineno}: chamada .{fn.attr}()")
    return len(findings), "\n".join(findings)


def run_pytest(args) -> tuple[int, str]:
    out_dir = str(Path(args.out).resolve())
    env = dict(os.environ)
    env["PYTHONPATH"] = out_dir + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # Plugins de terceiros (opik, langsmith, seleniumbase...) abrem clientes de
    # telemetria na inicializacao e custam ~10s por execucao. A verificacao do
    # codigo gerado nao precisa deles.
    if not args.pytest_plugins:
        env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    cmd = [sys.executable, "-m", "pytest", str(Path(args.tests).resolve()),
           "-x", "-q", "--tb=short", "--no-header", "-p", "no:cacheprovider"]
    try:
        proc = subprocess.run(
            cmd,
            cwd=out_dir if Path(args.out).exists() else None,
            env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=args.test_timeout,
        )
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"TIMEOUT: pytest excedeu {args.test_timeout}s"


def _mark_approved(out_dir: Path, approved: bool, round_no: int) -> None:
    """Completa a telemetria do meta.json com o veredito da rodada."""
    meta_path = out_dir / "meta.json"
    if not meta_path.exists():
        return
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        telemetry = meta.setdefault("telemetry", {})
        telemetry["approved"] = approved
        telemetry["round"] = round_no
        telemetry.setdefault("provider", meta.get("provider"))
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2),
                             encoding="utf-8")
    except Exception:
        pass


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Ciclo spec -> chat web -> pytest -> revisao.")
    p.add_argument("--spec", required=True, help="arquivo com a especificacao")
    p.add_argument("--tests", required=True, help="diretorio com os testes pytest")
    p.add_argument("--out", default="out", help="destino do codigo gerado")
    p.add_argument("--logs", default="logs", help="destino dos logs")
    p.add_argument("--chat-url", default=None,
                   help="conversa existente a continuar (padrao: abre uma nova)")
    p.add_argument("--rounds", type=int, default=3, help="maximo de iteracoes")
    p.add_argument("--max-err-chars", type=int, default=3000,
                   help="tamanho maximo do traceback reenviado ao Gemini")
    p.add_argument("--settle", type=float, default=3.0)
    p.add_argument("--timeout", type=int, default=300)
    p.add_argument("--pytest-plugins", action="store_true",
                   help="mantem o autoload de plugins de terceiros no pytest "
                        "(padrao: desligado, economiza ~10s por rodada)")
    p.add_argument("--no-lint", action="store_true", help="desliga o gate do ruff")
    p.add_argument("--no-security", action="store_true",
                   help="desliga a barreira estatica (processo/rede/exec dinamico)")
    p.add_argument("--test-timeout", type=int, default=300,
                   help="segundos maximos para a bateria de testes")
    p.add_argument("--bridge-timeout", type=int, default=None,
                   help="timeout total do subprocess da ponte em segundos "
                        "(padrao: --timeout + login 300 + captcha 180 + 120)")
    p.add_argument("--bridge", default=None,
                   help="ponte a usar (padrao: gemini_bridge.py; ex.: chatgpt_bridge.py)")
    p.add_argument("--always-new-chat", action="store_true",
                   help="abre conversa nova em cada rodada (necessario no ChatGPT)")
    args = p.parse_args(argv)

    out_dir = Path(args.out).resolve()
    log_dir = Path(args.logs).resolve()
    log_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    chat_url = None
    err_file = None
    prev_digest = ""
    t0 = time.time()

    for round_no in range(1, args.rounds + 1):
        print(f"[round {round_no}/{args.rounds}] enviando spec ao chat...", flush=True)

        bridge_timeout = args.bridge_timeout or (args.timeout + 600)
        try:
            proc = subprocess.run(bridge_cmd(args, round_no, chat_url, err_file),
                                  capture_output=True, text=True,
                                  encoding="utf-8", errors="replace",
                                  timeout=bridge_timeout)
        except subprocess.TimeoutExpired:
            print(f"  falha na ponte: timeout de {bridge_timeout}s no "
                  "subprocess (exit 124)")
            return 124
        if proc.returncode != 0:
            msg = (proc.stderr or proc.stdout or "").strip().splitlines()
            print(f"  falha na ponte (exit {proc.returncode}): "
                  f"{msg[-1] if msg else 'sem detalhe'}")
            return proc.returncode

        meta_path = out_dir / "meta.json"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            chat_url = meta.get("chat_url") or chat_url
            files = meta.get("files", [])
        else:
            files = []

        files = recover_expected_files(out_dir, files, args.spec, args.tests)
        print(f"  recebido: {len(files)} arquivo(s) -> {out_dir}")

        lint_code, lint_out, fixes = ((None, "", 0) if args.no_lint
                                      else resolve_lint(files))
        lint_note = ""
        if lint_code not in (None, 0):
            n = len([ln for ln in lint_out.splitlines() if ln.strip()])
            lint_note = "RUFF:\n" + _tail(lint_out, args.max_err_chars) + "\n\n"
            print(f"  ruff: {n} linha(s) de problema (restante)")
        elif fixes:
            print(f"  ruff: {fixes} correcao(oes) automatica(s)")
        else:
            print("  ruff: limpo")

        # Congela a versao FINAL da rodada (depois do --fix), antes da proxima.
        digest = snapshot_round(files, out_dir, round_no)
        if digest and digest == prev_digest:
            print(f"  codigo identico a rodada anterior ({digest[:12]}); abortando.")
            return 1
        prev_digest = digest

        sec_count, sec_text = (0, "") if args.no_security else security_scan(files)
        sec_note = ""
        if sec_count:
            sec_note = "SEGURANCA:\n" + _tail(sec_text, args.max_err_chars) + "\n\n"
            print(f"  seguranca: {sec_count} construcao(oes) bloqueada(s)")

        code, output = run_pytest(args)
        (log_dir / f"pytest_{round_no}.log").write_text(output, encoding="utf-8")

        _mark_approved(out_dir, code == 0 and lint_code in (0, None)
                       and sec_count == 0, round_no)
        if code == 0 and lint_code in (0, None) and sec_count == 0:
            print(f"  OK (pytest {_counts(output)}) em {round(time.time() - t0, 1)}s")
            print(f"  entrega: {out_dir}  |  historico: round_N/")
            return 0

        status = f"pytest {_counts(output)}"
        if lint_code not in (None, 0):
            status += " + ruff"
        if sec_count:
            status += " + seguranca"
        print(f"  FALHOU ({status}) -> {log_dir / f'pytest_{round_no}.log'}")
        err_file = log_dir / f"err_{round_no}.txt"
        err_file.write_text(_tail(lint_note + sec_note + output, args.max_err_chars),
                            encoding="utf-8")
        print(f"  feedback truncado: {err_file.stat().st_size} bytes")

    print(f"limite de {args.rounds} rodada(s) atingido; revisao manual necessaria.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
