#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testa context_slim num lote pequeno de arquivos copiados do vault. Nao escreve no vault."""

import os
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
VAULT = Path(os.environ.get("OBSIDIAN_VAULT", "./vault"))
BUDGET = HERE / "out_context_budget" / "context_budget.py"
REPORT = HERE / "out_context_budget" / "report.json"
SLIM = HERE / "out_context_slim" / "context_slim.py"


def main() -> int:
    if not REPORT.exists():
        proc = subprocess.run([sys.executable, str(BUDGET), str(VAULT), "--out", str(REPORT)],
                              capture_output=True, text=True, encoding="utf-8")
        if proc.returncode != 0:
            print(proc.stderr, file=sys.stderr)
            return 2

    report = json.loads(REPORT.read_text(encoding="utf-8"))
    flagged = [i for i in report["items"] if i["flag"] and i["path"].lower().endswith(".md")]
    flagged.sort(key=lambda i: i["tokens"], reverse=True)
    picked = flagged[:5]
    if not picked:
        print("ERRO: nenhum arquivo marcado encontrado.", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory() as tmp:
        sandbox = Path(tmp)
        for item in picked:
            src = VAULT / item["path"]
            dst = sandbox / item["path"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

        proc = subprocess.run([sys.executable, str(SLIM), str(sandbox), "--apply"],
                              capture_output=True, text=True, encoding="utf-8")
        if proc.returncode != 0:
            print(proc.stderr, file=sys.stderr)
            return 3

        summary = json.loads(proc.stdout)
        print(json.dumps({
            "arquivos": [
                {"path": i["path"], "tokens_antes": i["tokens"], "flagged": i["flag"]}
                for i in picked
            ],
            "resultado": summary,
        }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
