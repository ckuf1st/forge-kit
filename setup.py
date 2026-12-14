#!/usr/bin/env python3
"""setup.py — ponto único de configuracao e login da pipeline.

Fluxo:
    python setup.py --provider gemini --vault "C:/meu/vault" --login
    python setup.py --check

Sem --login, apenas grava forge.config.json (ignorado pelo git).
Com --login, abre a janela do provider escolhido e espera o login automatico.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent
PIPELINE = ROOT / "pipeline"
CONFIG = ROOT / "forge.config.json"

# As 10 pontes (fase das pontes): todas registradas; as 6 novas
# (claude/copilot/huggingchat/kimi/mistral/zai) sao experimentais e so
# validadas offline/fixture ate validacao manual no site real logado.
BRIDGES = {
    "gemini": "gemini_bridge.py",
    "deepseek": "deepseek_bridge.py",
    "chatgpt": "chatgpt_bridge.py",
    "qwen": "qwen_bridge.py",
    "claude": "claude_bridge.py",
    "copilot": "copilot_bridge.py",
    "huggingchat": "huggingchat_bridge.py",
    "kimi": "kimi_bridge.py",
    "mistral": "mistral_bridge.py",
    "zai": "zai_bridge.py",
}


def save_config(provider: str, vault: str, timeout: int) -> dict:
    data = {"provider": provider, "vault": vault, "login_timeout": timeout}
    CONFIG.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def load_config() -> dict:
    if not CONFIG.is_file():
        raise FileNotFoundError(
            f"Config ausente: {CONFIG}. Rode: python setup.py --provider gemini"
        )
    data = json.loads(CONFIG.read_text(encoding="utf-8"))
    if data.get("provider") not in BRIDGES:
        raise ValueError(f"Provider invalido na config: {data.get('provider')}")
    return data


def bridge_command(provider: str, args: list[str]) -> list[str]:
    script = PIPELINE / BRIDGES[provider]
    if not script.is_file():
        raise FileNotFoundError(f"Ponte nao encontrada: {script}")
    return [sys.executable, str(script), *args]


def run_bridge(provider: str, args: list[str]) -> int:
    cmd = bridge_command(provider, args)
    print("executando:", " ".join(cmd[1:]), flush=True)
    return subprocess.call(cmd, cwd=str(PIPELINE))


def check(provider: str | None = None) -> int:
    cfg = load_config()
    chosen = provider or cfg["provider"]
    vault = Path(cfg["vault"])
    print(json.dumps({
        "config": str(CONFIG),
        "provider": chosen,
        "bridge": str(PIPELINE / BRIDGES[chosen]),
        "vault": str(vault),
        "vault_existe": vault.is_dir(),
    }, ensure_ascii=False))
    return run_bridge(chosen, ["--dry-run"])


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Configura e autentica a pipeline forge-kit.")
    p.add_argument("--provider", choices=sorted(BRIDGES), default="gemini")
    p.add_argument("--vault", default=None, help="Caminho do vault Obsidian (opcional)")
    p.add_argument("--login", action="store_true", help="Abre a janela e espera o login")
    p.add_argument("--check", action="store_true", help="Verifica config e sessao")
    p.add_argument("--timeout", type=int, default=600, help="Segundos para o login")
    args = p.parse_args(argv)

    if args.check:
        return check()

    vault = args.vault or __import__("os").environ.get("OBSIDIAN_VAULT", "")
    if not vault:
        print("ERRO: informe --vault ou defina OBSIDIAN_VAULT.", file=sys.stderr)
        return 2

    cfg = save_config(args.provider, str(Path(vault).resolve()), args.timeout)
    print(json.dumps({"status": "configurado", **cfg}, ensure_ascii=False))

    if args.login:
        code = run_bridge(args.provider, ["--login", "--login-timeout", str(args.timeout)])
        if code != 0:
            return code
        return check(args.provider)

    print("Proximo passo: python setup.py --login")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
