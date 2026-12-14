#!/usr/bin/env python3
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
    # Contrato identico ao das bridges reais: o loop.py passa --split,
    # --overwrite, --json, --settle, --timeout, --new-chat/--chat-url e
    # --followup-file; aceitar todos evita o exemplo quebrar por flag novo.
    p = argparse.ArgumentParser()
    p.add_argument("--prompt")
    p.add_argument("--prompt-file")
    p.add_argument("--out-dir", default="out")
    p.add_argument("--profile", default=".profile")
    p.add_argument("--chat-url")
    p.add_argument("--followup-file")
    p.add_argument("--login", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--new-chat", action="store_true")
    p.add_argument("--split", action="store_true")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--settle", type=float, default=3.0)
    p.add_argument("--timeout", type=int, default=300)
    p.add_argument("--login-timeout", type=int, default=300)
    p.add_argument("--captcha-timeout", type=int, default=180)
    p.add_argument("--max-continues", type=int, default=2)
    p.add_argument("--preview", type=int, default=200)
    p.add_argument("--round", type=int, default=None)
    a = p.parse_args()

    if a.dry_run or a.login:
        print(json.dumps({"status": "ready", "logged_in": True,
                          "profile": a.profile}))
        return 0

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "calc.py").write_text(FIXED if a.followup_file else BROKEN, encoding="utf-8")
    (out / "response.md").write_text("# resposta simulada\n", encoding="utf-8")

    meta = {
        "provider": "fake",
        "chars": 20,
        "blocks": 1,
        "files": [str(out / "calc.py")],
        "chat_url": "https://gemini.google.com/app/fake-conversa-123",
        "out_dir": str(out),
        "telemetry": {"provider": "fake", "round": a.round,
                      "wall_time_s": 0.0, "prompt_chars": 0,
                      "response_chars": 20, "chars_estimated": 20,
                      "continues": 0, "approved": None},
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
