# pipeline_digest.py
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

PASSED_PATTERN = re.compile(r"(\d+)\s+passed")
FAILED_PATTERN = re.compile(r"(\d+)\s+(?:failed|error)")


def _infer_provider(dir_name: str) -> str:
    lower_name = dir_name.lower()
    for provider in ("chatgpt", "deepseek", "qwen"):
        if provider in lower_name:
            return provider
    return "gemini"


def _read_metadata(meta_path: Path) -> dict[str, Any]:
    if not meta_path.is_file():
        return {}
    try:
        raw_content = meta_path.read_text(encoding="utf-8")
        parsed = json.loads(raw_content)
        return parsed if isinstance(parsed, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _parse_logs(logs_dir: Path) -> dict[str, int]:
    metrics = {
        "tests_passed": 0,
        "tests_failed": 0,
        "err_files": 0,
        "ruff_auto": 0,
        "ruff_issues": 0,
    }
    if not logs_dir.is_dir():
        return metrics

    metrics["err_files"] = sum(
        1 for entry in logs_dir.glob("err_*.txt") if entry.is_file()
    )

    for log_file in logs_dir.iterdir():
        if not log_file.is_file():
            continue
        try:
            content = log_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        if log_file.name.startswith("pytest_") and log_file.suffix == ".log":
            for match in PASSED_PATTERN.finditer(content):
                metrics["tests_passed"] += int(match.group(1))
            for match in FAILED_PATTERN.finditer(content):
                metrics["tests_failed"] += int(match.group(1))

        for line in content.splitlines():
            lower_line = line.lower()
            if "correcao" in lower_line or "correção" in lower_line:
                metrics["ruff_auto"] += 1
            if "ruff:" in lower_line and "problema" in lower_line:
                metrics["ruff_issues"] += 1

    return metrics


def scan_runs(root: str | Path) -> list[dict[str, Any]]:
    root_path = Path(root)
    if not root_path.exists():
        raise FileNotFoundError(f"Diretorio raiz nao encontrado: {root_path}")

    runs: list[dict[str, Any]] = []
    for child in root_path.iterdir():
        if not child.is_dir() or not child.name.startswith("out_"):
            continue

        run_suffix = child.name[4:]
        metadata = _read_metadata(child / "meta.json")
        files_value = metadata.get("files")
        files_count = len(files_value) if isinstance(files_value, list) else 0

        raw_timestamp = metadata.get("timestamp")
        timestamp = str(raw_timestamp) if raw_timestamp is not None else ""

        logs_dir = root_path / f"logs_{run_suffix}"
        log_metrics = _parse_logs(logs_dir)

        runs.append(
            {
                "name": run_suffix,
                "provider": _infer_provider(child.name),
                "timestamp": timestamp,
                "files": files_count,
                "chars": int(metadata.get("chars") or 0),
                "continues": int(metadata.get("continues") or 0),
                "elapsed_s": float(metadata.get("elapsed_s") or 0.0),
                "tests_passed": log_metrics["tests_passed"],
                "tests_failed": log_metrics["tests_failed"],
                "err_files": log_metrics["err_files"],
                "ruff_auto": log_metrics["ruff_auto"],
                "ruff_issues": log_metrics["ruff_issues"],
            }
        )

    runs.sort(key=lambda entry: entry["timestamp"])
    return runs


def digest(root: str | Path) -> dict[str, Any]:
    runs = scan_runs(root)
    summary = {
        "runs": len(runs),
        "tests_passed": sum(run["tests_passed"] for run in runs),
        "tests_failed": sum(run["tests_failed"] for run in runs),
    }
    return {"runs": runs, "summary": summary}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Consolida os resultados das execucoes da pipeline."
    )
    parser.add_argument("raiz", help="Diretorio raiz contendo as saidas.")
    parser.add_argument(
        "--out",
        dest="out_file",
        default=None,
        help="Caminho do arquivo JSON de saida completo.",
    )
    parsed_args = parser.parse_args(argv)

    report = digest(parsed_args.raiz)
    if parsed_args.out_file:
        out_path = Path(parsed_args.out_file)
        out_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    print(json.dumps(report["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
