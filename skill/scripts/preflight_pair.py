#!/usr/bin/env python3
"""Checagem rápida de alinhamento spec <-> testes antes de gastar cota do chat.

Uso:
    python preflight_pair.py prompts/X_spec.md tests/test_X.py
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

BAD_WORDS = ("etc.", "robusto", "adequado", "melhor", "simples")


def score_spec(text: str) -> tuple[int, list[str]]:
    issues: list[str] = []
    rules = [
        ("Escreva" in text or "Implemente" in text,
         "sem comando claro (Escreva/Implemente)"),
        ("{" in text and ":" in text, "sem estrutura de retorno ({ e :)"),
        (bool(re.search(r"FileNotFoundError|ValueError|erro|inv.lid", text, re.I)),
         "sem tratamento de erro"),
        ("CLI" in text or "python " in text, "sem contrato de CLI"),
        ("biblioteca padrão" in text.lower() or "stdlib" in text.lower(),
         "sem restrição de dependência"),
        (".py" in text or "arquivo" in text.lower(), "sem nome de arquivo"),
        (len(text) >= 200, "texto muito curto"),
    ]
    score = sum(1 for ok, _ in rules if ok)
    issues += [msg for ok, msg in rules if not ok]
    for word in BAD_WORDS:
        if re.search(rf"\b{re.escape(word)}\b", text, re.I):
            score -= 1
            issues.append(f"palavra ambígua: {word}")
    return max(0, score), issues


def test_names(path: Path) -> list[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return []
    return [n.name for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            and n.name.startswith("test_")]


def main() -> int:
    if len(sys.argv) != 3:
        print("Uso: preflight_pair.py SPEC TESTE", file=sys.stderr)
        return 2
    spec_path, test_path = Path(sys.argv[1]), Path(sys.argv[2])
    for p in (spec_path, test_path):
        if not p.is_file():
            print(f"ERRO: arquivo não encontrado: {p}", file=sys.stderr)
            return 2

    spec = spec_path.read_text(encoding="utf-8")
    score, issues = score_spec(spec)
    words = set(re.findall(r"[a-z]{3,}", spec.lower()))
    weak = []
    for name in test_names(test_path):
        tokens = [w for w in re.findall(r"[a-z]{3,}", name.lower())
                  if w != "test"]
        if tokens and not any(w in words for w in tokens):
            weak.append(name)

    result = {
        "spec_score": score,
        "spec_issues": issues,
        "tests": len(test_names(test_path)),
        "tests_sem_termo_no_spec": weak,
        "ready": score >= 5 and not weak,
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
