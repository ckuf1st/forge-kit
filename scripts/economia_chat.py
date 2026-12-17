#!/usr/bin/env python3
"""economia_chat.py — relatorio de economia do caminho chat (sem API).

Premissa declarada: a economia do forge-kit e NAO pagar token/quota de
API — o codigo e gerado no chat direto do navegador, sem chave, sem
cartao e sem ficar refem de quota. Por isso este relatorio NAO inventa
um baseline de preco de API: ele mede o que o caminho chat realmente
custa em tempo de parede, rodadas e chars trafegados, e qual a taxa de
aprovacao (pytest verde) por provider. E com esses numeros que se decide
se uma ponte experimental vale o tempo de validacao manual.

Uso:
    python scripts/economia_chat.py out_*/meta.json
    python scripts/economia_chat.py --glob "out_*/meta.json" --json
"""

from __future__ import annotations

import argparse
import glob as glob_mod
import json
import sys
from pathlib import Path


def load_metas(paths: list[str]) -> list[dict]:
    metas = []
    for raw in paths:
        for hit in sorted(glob_mod.glob(raw)) or [raw]:
            path = Path(hit)
            if path.is_dir():
                path = path / "meta.json"
            if not path.is_file():
                continue
            try:
                metas.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
    return metas


def summarize(metas: list[dict]) -> dict:
    by_provider: dict[str, dict] = {}
    for meta in metas:
        tel = meta.get("telemetry") or {}
        provider = tel.get("provider") or meta.get("provider") or "?"
        row = by_provider.setdefault(provider, {
            "provider": provider, "tarefas": 0, "rodadas": 0,
            "tempo_parede_s": 0.0, "chars_estimados": 0,
            "aprovadas": 0, "avaliadas": 0, "warnings": 0,
        })
        row["tarefas"] += 1
        row["rodadas"] += int(tel.get("round") or 1)
        row["tempo_parede_s"] += float(
            tel.get("wall_time_s") or meta.get("elapsed_s") or 0)
        row["chars_estimados"] += int(
            tel.get("chars_estimated") or meta.get("chars") or 0)
        if tel.get("approved") is not None:
            row["avaliadas"] += 1
            row["aprovadas"] += int(bool(tel["approved"]))
        if meta.get("warning"):
            row["warnings"] += 1
    rows = []
    for row in sorted(by_provider.values(), key=lambda r: r["provider"]):
        row["tempo_parede_s"] = round(row["tempo_parede_s"], 1)
        row["taxa_aprovacao"] = (
            round(row["aprovadas"] / row["avaliadas"], 3)
            if row["avaliadas"] else None)
        rows.append(row)
    return {
        "premissa": "economia = nao pagar token/quota de API; mede-se "
                    "tempo, rodadas, chars e aprovacao do caminho chat. "
                    "Sem baseline de preco de API inventado.",
        "tarefas": len(metas),
        "providers": rows,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("paths", nargs="*", help="arquivos meta.json ou pastas out_*")
    p.add_argument("--glob", default=None, help="padrao glob de meta.json")
    p.add_argument("--json", action="store_true", help="saida em JSON")
    args = p.parse_args(argv)
    paths = list(args.paths) + ([args.glob] if args.glob else [])
    if not paths:
        print("ERRO: informe meta.json (ex.: out_*/meta.json)", file=sys.stderr)
        return 2
    report = summarize(load_metas(paths))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(report["premissa"])
    print(f"tarefas: {report['tarefas']}")
    for row in report["providers"]:
        taxa = ("-" if row["taxa_aprovacao"] is None
                else f"{row['taxa_aprovacao']:.0%}")
        print(f"  {row['provider']}: {row['tarefas']} tarefa(s), "
              f"{row['rodadas']} rodada(s), {row['tempo_parede_s']}s, "
              f"{row['chars_estimados']} chars, aprovacao {taxa}, "
              f"{row['warnings']} warning(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
