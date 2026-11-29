#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prepara (sem aplicar) um plano de correcao dos links quebrados do vault.

- reindexa o vault com vault_index.py
- gera sugestoes com fix_links.py
- classifica por confianca (difflib) em 'auto' e 'review'
- faz backup apenas das notas afetadas
- simula a aplicacao numa copia temporaria
- grava link_fix_plan.json

Nao escreve nenhum arquivo dentro do vault.
"""

from __future__ import annotations
import os

import json
import shutil
import sys
import tempfile
from difflib import SequenceMatcher
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
sys.path.insert(0, str(TOOLS))

import fix_links  # noqa: E402
import vault_index  # noqa: E402

VAULT = Path(os.environ.get("OBSIDIAN_VAULT", "./vault"))
INDEX_PATH = HERE / "out" / "vault_index.json"
PLAN_PATH = HERE / "link_fix_plan.json"
BACKUP = HERE / "link_fix_backup"


def confidence(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def main() -> int:
    if not VAULT.is_dir():
        print(f"ERRO: vault nao encontrado: {VAULT}", file=sys.stderr)
        return 2

    index = vault_index.index_vault(VAULT)
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")

    suggestions = fix_links.suggest_fixes(index, limit=3)
    plan = []
    for s in suggestions["suggestions"]:
        cands = s["candidates"]
        scores = [confidence(s["broken"], c) for c in cands]
        top = scores[0]
        margin = top - scores[1] if len(scores) > 1 else 1.0
        decision = "auto" if top >= 0.85 and margin >= 0.08 else "review"
        plan.append({
            "note": s["note"],
            "broken": s["broken"],
            "candidate": cands[0],
            "all_candidates": cands,
            "confidence": round(top, 3),
            "decision": decision,
        })

    plan.sort(key=lambda e: (e["decision"], e["note"], e["broken"]))
    PLAN_PATH.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")

    # Backup somente das notas que o plano pretende alterar.
    if BACKUP.exists():
        shutil.rmtree(BACKUP)
    affected = sorted({e["note"] for e in plan})
    for rel in affected:
        src = VAULT / rel
        if not src.is_file():
            continue
        dst = BACKUP / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    # Simulacao: aplica o plano 'auto' numa copia temporaria.
    simulated = 0
    with tempfile.TemporaryDirectory() as tmp:
        sandbox = Path(tmp)
        for rel in affected:
            src = VAULT / rel
            if src.is_file():
                dst = sandbox / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        mapping: dict[str, dict[str, str]] = {}
        for e in plan:
            if e["decision"] == "auto":
                mapping.setdefault(e["note"], {})[e["broken"]] = e["candidate"]
        simulated = fix_links.apply_suggestions(index, mapping, sandbox)["count"]

    auto = sum(1 for e in plan if e["decision"] == "auto")
    review = sum(1 for e in plan if e["decision"] == "review")
    print(json.dumps({
        "broken_total": index["summary"]["broken_links"],
        "with_suggestion": len(plan),
        "auto": auto,
        "review": review,
        "backup_files": len(affected),
        "simulated_changes": simulated,
        "plan": str(PLAN_PATH),
        "backup": str(BACKUP),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
