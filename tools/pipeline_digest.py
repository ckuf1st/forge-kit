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
PYTEST_LOG_PATTERN = re.compile(r"^pytest_(\d+)\.log$")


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


def _count_pytest_results(content: str) -> tuple[int, int]:
    passed_count = sum(
        int(match.group(1)) for match in PASSED_PATTERN.finditer(content)
    )
    failed_count = sum(
        int(match.group(1)) for match in FAILED_PATTERN.finditer(content)
    )
    return passed_count, failed_count


def _parse_logs(logs_dir: Path) -> dict[str, int]:
    metrics = {
        "tests_passed": 0,
        "tests_failed": 0,
        "err_files": 0,
        "ruff_auto": 0,
        "ruff_issues": 0,
        "last_passed": 0,
        "last_failed": 0,
    }
    if not logs_dir.is_dir():
        return metrics

    metrics["err_files"] = sum(
        1 for entry in logs_dir.glob("err_*.txt") if entry.is_file()
    )

    highest_pytest_round = -1
    for log_file in logs_dir.iterdir():
        if not log_file.is_file():
            continue
        try:
            content = log_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        if log_file.name.startswith("pytest_") and log_file.suffix == ".log":
            passed_count, failed_count = _count_pytest_results(content)
            metrics["tests_passed"] += passed_count
            metrics["tests_failed"] += failed_count

            round_match = PYTEST_LOG_PATTERN.match(log_file.name)
            if round_match:
                round_number = int(round_match.group(1))
                if round_number > highest_pytest_round:
                    highest_pytest_round = round_number
                    metrics["last_passed"] = passed_count
                    metrics["last_failed"] = failed_count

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
                "last_passed": log_metrics["last_passed"],
                "last_failed": log_metrics["last_failed"],
            }
        )

    runs.sort(key=lambda entry: entry["timestamp"])
    return runs


def digest(
    root: str | Path,
    latest: bool = False,
    final: bool = False,
) -> dict[str, Any]:
    runs = scan_runs(root)
    if latest:
        latest_by_name: dict[str, dict[str, Any]] = {}
        for run in runs:
            name = run["name"]
            existing = latest_by_name.get(name)
            if existing is None or run["timestamp"] >= existing["timestamp"]:
                latest_by_name[name] = run
        runs = sorted(latest_by_name.values(), key=lambda entry: entry["timestamp"])

    if final:
        processed_runs: list[dict[str, Any]] = []
        for run in runs:
            updated_run = dict(run)
            updated_run["tests_passed"] = updated_run["last_passed"]
            updated_run["tests_failed"] = updated_run["last_failed"]
            processed_runs.append(updated_run)
        runs = processed_runs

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
    parser.add_argument(
        "--latest",
        action="store_true",
        help="Considera apenas a execucao mais recente de cada programa.",
    )
    parser.add_argument(
        "--final",
        action="store_true",
        help="Usa os resultados da ultima rodada de pytest de cada execucao.",
    )
    parsed_args = parser.parse_args(argv)

    report = digest(
        parsed_args.raiz,
        latest=parsed_args.latest,
        final=parsed_args.final,
    )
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
