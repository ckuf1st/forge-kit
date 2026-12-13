# forge.py
import argparse
import contextlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

STYLE_RULE = (
    "Requisitos de estilo obrigatórios:\n"
    "- O código deve passar em `ruff check` sem violações.\n"
    "- Imports ordenados, um por linha, sem imports ou variáveis não usados.\n"
    "- Use nomes descritivos; evite `data`, `temp`, `foo`, `result2`."
)


CONTEXT_HEADER = "Contexto local extraido do indice (nao copiar integralmente):"


def build_prompt(spec_text: str, snippets: dict | None = None) -> str:
    if snippets and snippets.get("results"):
        prompt = spec_text
        if "ruff check" not in prompt.lower():
            prompt = f"{prompt}\n\n{STYLE_RULE}"
        lines = [CONTEXT_HEADER]
        for r in snippets["results"]:
            lines.append(
                f"- {r['path']}:{r['start_line']}-{r['end_line']} "
                f"[{r['tokens']} tokens]\n{r['text']}"
            )
        return f"{prompt}\n\n" + "\n".join(lines) + "\n\n"
    if "ruff check" in spec_text.lower():
        return spec_text
    return f"{spec_text}\n\n{STYLE_RULE}\n\n"


def _load_checker(spec_check_path: Path | str | None = None):
    # Caminho explicito e autoritativo: se nao carregar, nao cai no
    # padrao em silencio (preflight avisa/falha).
    if spec_check_path is not None:
        candidates = [Path(spec_check_path)]
    else:
        here = Path(__file__).resolve().parent
        candidates = [
            here.parent / "tools" / "spec_check.py",
            here / "spec_check.py",
            here.parent / "spec_check.py",
        ]

    for candidate in candidates:
        if not candidate.is_file():
            continue
        with contextlib.suppress(
            ImportError,
            OSError,
            SyntaxError,
            AttributeError,
            ValueError,
            RuntimeError,
        ):
            spec = importlib.util.spec_from_file_location(
                f"spec_check_{abs(hash(candidate))}", candidate
            )
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            check_fn = getattr(module, "check", None)
            if callable(check_fn):
                return check_fn
    return None


def preflight(
    spec_text: str,
    min_score: int = 5,
    checker=None,
    spec_check_path: Path | str | None = None,
) -> dict:
    resolved_checker = checker
    if resolved_checker is None:
        resolved_checker = _load_checker(spec_check_path)

    if resolved_checker is None:
        # Gate pulado nunca e silencioso: warning visivel no veredito.
        # Caminho explicito que nao carrega e erro de configuracao: falha.
        warning = (
            "preflight PULADO: spec_check.py nao encontrado/carregavel; "
            "a spec NAO foi validada"
        )
        return {
            "ok": spec_check_path is None,
            "score": None,
            "issues": [warning],
            "skipped": True,
            "warning": warning,
        }

    evaluation = resolved_checker(spec_text)
    score = evaluation["score"]
    issues = list(evaluation.get("issues", []))
    return {
        "ok": bool(score >= min_score),
        "score": score,
        "issues": issues,
        "skipped": False,
    }


def resolve_resume(directory: Path | str) -> str:
    """Recupera a URL da conversa de uma execução anterior."""
    meta_path = Path(directory) / "meta.json"
    if not meta_path.is_file():
        raise FileNotFoundError(f"meta.json não encontrado em {directory}")
    url = json.loads(meta_path.read_text(encoding="utf-8")).get("chat_url", "")
    if not url:
        raise ValueError(f"sem chat_url em {meta_path}")
    return url


def _load_corpus_query(corpus_path: Path | str | None = None):
    if corpus_path is not None:
        candidates = [Path(corpus_path)]
    else:
        here = Path(__file__).resolve().parent
        candidates = [
            here.parent / "tools" / "corpus_query.py",
            here / "corpus_query.py",
            here.parent / "corpus_query.py",
            here / "out_corpus_query" / "corpus_query.py",
        ]
    for candidate in candidates:
        if not candidate.is_file():
            continue
        with contextlib.suppress(
            ImportError, OSError, SyntaxError, AttributeError, ValueError, RuntimeError
        ):
            spec = importlib.util.spec_from_file_location(
                f"corpus_query_{abs(hash(candidate))}", candidate
            )
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            if callable(getattr(module, "query", None)):
                return module
    return None


def context_snippets(
    index_path,
    terms: str,
    top: int = 3,
    budget: int = 1200,
    corpus_query=None,
    corpus_path=None,
) -> dict:
    index_file = Path(index_path)
    if not index_file.is_file():
        raise FileNotFoundError(f"Indice nao encontrado: {index_file}")

    module = corpus_query or _load_corpus_query(corpus_path)
    if module is None:
        warning = (
            "contexto PULADO: corpus_query.py nao encontrado/carregavel; "
            "nenhum snippet foi injetado"
        )
        return {"terms": terms, "results": [], "tokens": 0, "matches": 0,
                "skipped": True, "warning": warning}

    index = json.loads(index_file.read_text(encoding="utf-8"))
    found = module.query(index, terms, top=top, budget=budget)
    results = [
        {
            "path": r["path"],
            "start_line": r["start_line"],
            "end_line": r["end_line"],
            "score": r["score"],
            "tokens": r["tokens"],
            "text": r["text"],
        }
        for r in found["results"]
    ]
    return {
        "terms": terms,
        "results": results,
        "tokens": found["summary"]["tokens"],
        "matches": found["summary"]["matches"],
        "skipped": False,
    }


def _resolve_loop(loop: Path | str | None) -> Path | None:
    if loop is not None:
        loop_path = Path(loop)
        return loop_path if loop_path.is_file() else None

    here = Path(__file__).resolve().parent
    for candidate in (here / "loop.py", here.parent / "loop.py"):
        if candidate.is_file():
            return candidate
    return None


def run(
    spec_path,
    tests_path,
    out,
    logs,
    rounds: int = 3,
    loop=None,
    checker=None,
    dry_run: bool = False,
    min_score: int = 5,
    spec_check_path=None,
    context_index=None,
    context_terms=None,
    context_top: int = 3,
    context_budget: int = 1200,
    corpus_query=None,
    corpus_path=None,
    bridge=None,
    no_security: bool = False,
    resume_from: Path | str | None = None,
) -> dict:
    spec_file = Path(spec_path)
    if not spec_file.is_file():
        raise FileNotFoundError(f"Spec nao encontrada: {spec_file}")

    spec_text = spec_file.read_text(encoding="utf-8")
    check_result = preflight(
        spec_text,
        min_score=min_score,
        checker=checker,
        spec_check_path=spec_check_path,
    )

    warnings: list[str] = []
    if check_result.get("warning"):
        warnings.append(check_result["warning"])

    if not check_result["ok"]:
        rejected = {
            "status": "rejected",
            "score": check_result["score"],
            "issues": check_result["issues"],
            "reason": "spec abaixo do minimo",
        }
        if warnings:
            rejected["warnings"] = warnings
        return rejected

    ctx = None
    if context_index is not None and context_terms:
        ctx = context_snippets(
            context_index,
            context_terms,
            top=context_top,
            budget=context_budget,
            corpus_query=corpus_query,
            corpus_path=corpus_path,
        )
        if ctx.get("warning"):
            warnings.append(ctx["warning"])
    elif context_index is not None or context_terms:
        # Um dos dois sem o outro era ignorado em silencio.
        warnings.append(
            "contexto PULADO: --context-index e --context-terms "
            "precisam ser passados juntos"
        )

    augmented_text = build_prompt(spec_text, ctx)

    if dry_run:
        result = {
            "status": "dry-run",
            "score": check_result["score"],
            "prompt_chars": len(augmented_text),
            "context_tokens": ctx["tokens"] if ctx else 0,
            "preflight_skipped": bool(check_result.get("skipped")),
        }
        if warnings:
            result["warnings"] = warnings
        return result

    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    augmented_path = out_dir / "augmented_spec.md"
    augmented_path.write_text(augmented_text, encoding="utf-8")

    loop_script = _resolve_loop(loop)
    if loop_script is None:
        result = {"status": "error", "reason": "loop.py nao encontrado"}
        if warnings:
            result["warnings"] = warnings
        return result

    cmd = [
        sys.executable,
        str(loop_script),
        "--spec",
        str(augmented_path),
        "--tests",
        str(tests_path),
        "--out",
        str(out_dir),
        "--logs",
        str(logs),
        "--rounds",
        str(rounds),
    ]
    if bridge:
        cmd += ["--bridge", str(bridge)]
        # Conversa Nova por rodada e o fallback do ChatGPT, mas nunca deve
        # sobrepor um resume explicito: retomar vale para todos os providers.
        if "chatgpt" in str(bridge).lower() and not resume_from:
            cmd.append("--always-new-chat")
    if no_security:
        cmd.append("--no-security")
    if resume_from:
        cmd += ["--chat-url", resolve_resume(resume_from)]

    completed = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    combined_output = f"{completed.stdout or ''}{completed.stderr or ''}"
    tail_lines = combined_output.splitlines()[-6:]
    tail = "\n".join(tail_lines)
    exit_code = completed.returncode

    result = {
        "status": "ok" if exit_code == 0 else "failed",
        "exit": exit_code,
        "score": check_result["score"],
        "tail": tail,
        "context_tokens": ctx["tokens"] if ctx else 0,
    }
    if warnings:
        result["warnings"] = warnings
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Porta de entrada da pipeline forge.")
    parser.add_argument("spec", help="Caminho para o arquivo de especificacao.")
    parser.add_argument("--tests", required=True, help="Caminho para os testes.")
    parser.add_argument("--out", default="out", help="Diretorio de saida.")
    parser.add_argument("--logs", default="logs", help="Diretorio de logs.")
    parser.add_argument("--rounds", type=int, default=3, help="Numero de rodadas.")
    parser.add_argument("--min-score", type=int, default=5, help="Score minimo da spec.")
    parser.add_argument("--spec-check", default=None, help="Caminho para spec_check.py.")
    parser.add_argument("--loop", default=None, help="Caminho para loop.py.")
    parser.add_argument("--dry-run", action="store_true", help="Executa apenas preflight.")
    parser.add_argument("--context-index", default=None, help="Indice do corpus_query.")
    parser.add_argument("--context-terms", default=None, help="Termos para consultar o indice.")
    parser.add_argument("--context-top", type=int, default=3)
    parser.add_argument("--context-budget", type=int, default=1200)
    parser.add_argument("--corpus-query", default=None, help="Caminho para corpus_query.py.")
    parser.add_argument("--bridge", default=None,
                        help="Ponte a usar (ex.: chatgpt_bridge.py).")
    parser.add_argument("--no-security", action="store_true",
                        help="desliga a barreira AST (para modulos que usam subprocess)")
    parser.add_argument("--resume", default=None,
                        help="retoma a conversa de uma execucao anterior (pasta out_*)")

    args = parser.parse_args(argv)

    result = run(
        spec_path=args.spec,
        tests_path=args.tests,
        out=args.out,
        logs=args.logs,
        rounds=args.rounds,
        loop=args.loop,
        dry_run=args.dry_run,
        min_score=args.min_score,
        spec_check_path=args.spec_check,
        context_index=args.context_index,
        context_terms=args.context_terms,
        context_top=args.context_top,
        context_budget=args.context_budget,
        corpus_path=args.corpus_query,
        bridge=args.bridge,
        no_security=args.no_security,
        resume_from=args.resume,
    )

    for warning in result.get("warnings", []):
        print(f"AVISO: {warning}", file=sys.stderr)
    print(json.dumps(result, ensure_ascii=False))

    status = result.get("status")
    if status in ("ok", "dry-run"):
        return 0
    if status == "rejected":
        return 2
    return 3


if __name__ == "__main__":
    sys.exit(main())
