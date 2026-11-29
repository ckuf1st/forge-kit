# kcli_core.py
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

TOOLS: dict[str, dict[str, Any]] = {
    "budget": {
        "script": "context_budget.py",
        "template": ["{path}", "--out", "{out}"],
        "description": "Mede tokens por arquivo",
    },
    "index": {
        "script": "vault_index.py",
        "template": ["{path}", "--out", "{out}"],
        "description": "Indexa notas Markdown",
    },
    "dedup": {
        "script": "media_dedup.py",
        "template": ["{path}", "--out", "{out}"],
        "description": "Encontra duplicatas (dry-run)",
    },
    "digest": {
        "script": "pipeline_digest.py",
        "template": ["{path}", "--out", "{out}"],
        "description": "Consolida execucoes da pipeline",
    },
    "outliers": {
        "script": "outlier_report.py",
        "template": ["{path}", "valor", "--out", "{out}"],
        "description": "Detecta outliers em CSV",
    },
    "slim": {
        "script": "context_slim.py",
        "template": ["{path}", "--out", "{out}"],
        "description": "Normaliza whitespace",
    },
}


def tool_names() -> list[str]:
    return sorted(TOOLS.keys())


def get_tool(name: str) -> dict[str, Any]:
    return TOOLS[name]


def build_command(
    name: str,
    path: str | Path,
    out: str | Path,
    tools_dir: str | Path,
    python: str | Path | None = None,
) -> list[str]:
    executable = str(python) if python is not None else sys.executable
    tool_entry = get_tool(name)
    args = [
        arg.replace("{path}", str(path)).replace("{out}", str(out))
        for arg in tool_entry["template"]
    ]
    script_path = str(Path(tools_dir) / tool_entry["script"])
    return [executable, script_path, *args]


def run_tool(
    name: str,
    path: str | Path,
    out: str | Path,
    tools_dir: str | Path,
    timeout: float = 120,
    python: str | Path | None = None,
) -> dict[str, Any]:
    cmd = build_command(name, path, out, tools_dir, python=python)
    start_time = time.time()

    if not Path(cmd[1]).is_file():
        elapsed = round(time.time() - start_time, 2)
        return {
            "tool": name,
            "ok": False,
            "exit": 127,
            "data": None,
            "error": "script ausente",
            "elapsed_s": elapsed,
            "command": cmd,
        }

    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        elapsed = round(time.time() - start_time, 2)
        return {
            "tool": name,
            "ok": False,
            "exit": 124,
            "data": None,
            "error": "timeout",
            "elapsed_s": elapsed,
            "command": cmd,
        }
    except FileNotFoundError:
        elapsed = round(time.time() - start_time, 2)
        return {
            "tool": name,
            "ok": False,
            "exit": 127,
            "data": None,
            "error": "script ausente",
            "elapsed_s": elapsed,
            "command": cmd,
        }

    elapsed = round(time.time() - start_time, 2)
    stdout_text = (completed.stdout or "").strip()
    stderr_text = (completed.stderr or "").strip()

    try:
        parsed_output: Any = json.loads(stdout_text)
    except json.JSONDecodeError:
        parsed_output = stdout_text[-500:]

    is_ok = completed.returncode == 0
    if is_ok:
        error_msg: str | None = None
    else:
        error_msg = (
            stderr_text[-300:] if stderr_text else f"exit {completed.returncode}"
        )

    return {
        "tool": name,
        "ok": is_ok,
        "exit": completed.returncode,
        "data": parsed_output,
        "error": error_msg,
        "elapsed_s": elapsed,
        "command": cmd,
    }
