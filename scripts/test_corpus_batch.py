#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Indexa os 5 arquivos pesados do lote e mede o custo de uma pergunta real. So le o vault."""

import os
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "out_corpus_query"))
import corpus_query as cq  # noqa: E402

VAULT = Path(os.environ.get("OBSIDIAN_VAULT", "./vault"))
REPORT = HERE / "out_context_budget" / "report.json"
INDEX_PATH = HERE / "out_corpus_query" / "index_lote5.json"
TERMS = "desigualdade inteligencia artificial"
BUDGET = 1200


def main() -> int:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    flagged = [i for i in report["items"] if i["flag"] and i["path"].lower().endswith(".md")]
    flagged.sort(key=lambda i: i["tokens"], reverse=True)
    picked = flagged[:5]
    paths = [VAULT / i["path"] for i in picked]
    original_tokens = sum(i["tokens"] for i in picked)

    index = cq.build_index(paths, size=40, overlap=5)
    INDEX_PATH.write_text(json.dumps(index, indent=2, ensure_ascii=False), encoding="utf-8")

    result = cq.query(index, TERMS, top=3, budget=BUDGET)
    print(json.dumps({
        "arquivos_indexados": len(paths),
        "tokens_nos_arquivos": original_tokens,
        "chunks_no_indice": index["summary"]["chunks"],
        "termos": TERMS,
        "matches": result["summary"]["matches"],
        "devolvidos": result["summary"]["returned"],
        "tokens_devolvidos": result["summary"]["tokens"],
        "top": [{"path": Path(r["path"]).name, "linha": r["start_line"],
                 "score": r["score"], "tokens": r["tokens"]}
                for r in result["results"]],
        "reducao": f"{result['summary']['tokens'] / original_tokens * 100:.4f}%",
        "indice": str(INDEX_PATH),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
