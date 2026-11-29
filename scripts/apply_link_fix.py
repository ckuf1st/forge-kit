#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Aplica (ou simula) um lote seguro de correcao de wikilinks.

Padrao: dry-run. So com --apply os arquivos sao escritos.
Exige que o backup em link_fix_backup/ exista.
"""

from __future__ import annotations
import os

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import fix_links  # noqa: E402

VAULT = Path(os.environ.get("OBSIDIAN_VAULT", "./vault"))
PLAN = HERE / "link_fix_plan.json"
BACKUP = HERE / "link_fix_backup"
INDEX = HERE / "out" / "vault_index.json"
BROKEN = "Memoria-Hermes"


def original_stem(index: dict, candidate: str) -> str:
    """Recupera a caixa original do nome do arquivo a partir do candidato minusculo."""
    for note in index["notes"]:
        stem = Path(note["path"]).stem
        if stem.lower() == candidate.lower():
            return stem
    return candidate


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true", help="escreve no vault (padrao: simula)")
    args = p.parse_args()

    if not BACKUP.is_dir():
        print("ERRO: backup ausente; rode prepare_link_fix.py primeiro.", file=sys.stderr)
        return 2

    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    entries = [e for e in plan if e["broken"] == BROKEN]
    if not entries:
        print("ERRO: lote Memoria-Hermes nao encontrado no plano.", file=sys.stderr)
        return 2

    candidate = entries[0]["candidate"]
    target = original_stem(index, candidate)
    mapping: dict[str, dict[str, str]] = {}
    for e in entries:
        mapping.setdefault(e["note"], {})[BROKEN] = target

    # Checagem de seguranca: toda nota do lote precisa ter backup identico ao original.
    for rel in mapping:
        src = VAULT / rel
        bkp = BACKUP / rel
        if not src.is_file() or not bkp.is_file():
            print(f"ERRO: backup faltando para {rel}", file=sys.stderr)
            return 2
        if src.read_bytes() != bkp.read_bytes():
            print(f"ERRO: vault mudou desde o backup: {rel}", file=sys.stderr)
            return 2

    if not args.apply:
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = Path(tmp)
            for rel in mapping:
                dst = sandbox / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(VAULT / rel, dst)
            result = fix_links.apply_suggestions(index, mapping, sandbox)
        print(json.dumps({"mode": "dry-run", "target": target,
                          "notes": len(mapping), "simulated_changes": result["count"],
                          "files": sorted(mapping)}, ensure_ascii=False))
        return 0

    result = fix_links.apply_suggestions(index, mapping, VAULT)
    print(json.dumps({"mode": "applied", "target": target,
                      "changed": result["count"], "files": result["changed"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
