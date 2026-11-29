#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fake_bridge.py — dublê do gemini_bridge para testar o loop.py sem rede.

Rodada 1 (sem --followup-file): grava uma implementacao incompleta.
Rodada 2+ (com --followup-file): grava a implementacao correta.
"""

import argparse
import json
from pathlib import Path

BROKEN = '''def parse_number(texto: str) -> float:
    if not texto or not texto.strip():
        raise ValueError("vazio")
    return float(texto.strip())
'''

FIXED = '''def parse_number(texto: str) -> float:
    if texto is None or not texto.strip():
        raise ValueError("entrada vazia")
    limpo = texto.strip().replace(" ", "").replace(",", ".")
    try:
        return float(limpo)
    except ValueError:
        raise ValueError(f"nao numerico: {texto!r}")
'''


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--prompt-file")
    p.add_argument("--out-dir", default="out")
    p.add_argument("--chat-url")
    p.add_argument("--followup-file")
    p.add_argument("--new-chat", action="store_true")
    p.add_argument("--split", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--settle", type=float, default=3.0)
    p.add_argument("--timeout", type=int, default=300)
    p.add_argument("--preview", type=int, default=200)
    a = p.parse_args()

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "calc.py").write_text(FIXED if a.followup_file else BROKEN, encoding="utf-8")
    (out / "response.md").write_text("# resposta simulada\n", encoding="utf-8")

    meta = {
        "chars": 20,
        "blocks": 1,
        "files": [str(out / "calc.py")],
        "chat_url": "https://gemini.google.com/app/fake-conversa-123",
        "out_dir": str(out),
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
