# morning_brief.py
import argparse
import json
from datetime import date
from pathlib import Path

REPORT_KEYS = ("daily", "digest", "triage", "budget")


def _as_dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def _as_list(value: object) -> list:
    return value if isinstance(value, list) else []


def _as_int(value: object) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return 0
    return 0


def _as_text(value: object) -> str:
    if isinstance(value, str):
        return value.replace("\n", " ")
    if value is None:
        return ""
    return str(value).replace("\n", " ")


def load_reports(paths: dict) -> dict:
    source_paths = _as_dict(paths)
    loaded_reports: dict[str, dict] = {}
    for key in REPORT_KEYS:
        raw_path = source_paths.get(key)
        if not raw_path:
            loaded_reports[key] = {}
            continue
        file_path = Path(raw_path)
        if not file_path.is_file():
            raise FileNotFoundError(f"Arquivo nao encontrado: {file_path}")
        content = file_path.read_text(encoding="utf-8")
        parsed = json.loads(content)
        loaded_reports[key] = parsed if isinstance(parsed, dict) else {}
    return loaded_reports


def _format_vault(daily: dict) -> list[str]:
    notes = [_as_dict(item) for item in _as_list(daily.get("notes"))]
    sorted_notes = sorted(
        notes,
        key=lambda note: _as_int(note.get("words")),
        reverse=True,
    )
    lines = ["## Vault", f"- {len(notes)} nota(s) modificadas"]
    for note in sorted_notes[:3]:
        title = _as_text(note.get("title"))
        words = _as_int(note.get("words"))
        lines.append(f"- {title} ({words} palavras)")
    return lines


def _format_pipeline(digest: dict) -> list[str]:
    summary = _as_dict(digest.get("summary"))
    runs = _as_int(summary.get("runs"))
    tests_passed = _as_int(summary.get("tests_passed"))
    tests_failed = _as_int(summary.get("tests_failed"))
    return [
        "## Pipeline",
        f"- {runs} execucoes, {tests_passed} testes aprovados, {tests_failed} reprovados",
    ]


def _format_errors(triage: dict) -> list[str]:
    groups = [_as_dict(item) for item in _as_list(triage.get("groups"))]
    lines = ["## Erros"]
    if not groups:
        lines.append("- nenhum erro agrupado")
        return lines
    sorted_groups = sorted(
        groups,
        key=lambda group: _as_int(group.get("count")),
        reverse=True,
    )
    for group in sorted_groups[:3]:
        count = _as_int(group.get("count"))
        signature = _as_text(group.get("signature"))
        lines.append(f"- {count}x {signature}")
    return lines


def _format_context(budget: dict) -> list[str]:
    summary = _as_dict(budget.get("summary"))
    flagged_count = _as_int(summary.get("flagged"))
    items = [_as_dict(item) for item in _as_list(budget.get("items"))]
    flagged_items = [item for item in items if item.get("flag") is True]
    sorted_items = sorted(
        flagged_items,
        key=lambda item: _as_int(item.get("tokens")),
        reverse=True,
    )
    lines = ["## Contexto", f"- {flagged_count} arquivo(s) acima do limite"]
    for item in sorted_items[:3]:
        item_path = _as_text(item.get("path"))
        tokens = _as_int(item.get("tokens"))
        lines.append(f"- {item_path} ({tokens} tokens)")
    return lines


def compose(reports: dict, limit: int = 1200) -> str:
    safe_reports = _as_dict(reports)
    daily = _as_dict(safe_reports.get("daily"))
    digest = _as_dict(safe_reports.get("digest"))
    triage = _as_dict(safe_reports.get("triage"))
    budget = _as_dict(safe_reports.get("budget"))

    raw_date = daily.get("date")
    brief_date = (
        raw_date.strip().replace("\n", " ")
        if isinstance(raw_date, str) and raw_date.strip()
        else date.today().isoformat()
    )

    sections = [
        [f"# Briefing {brief_date}"],
        _format_vault(daily),
        _format_pipeline(digest),
        _format_errors(triage),
        _format_context(budget),
    ]
    briefing = "\n\n".join("\n".join(section) for section in sections)

    safe_limit = max(0, _as_int(limit))
    if len(briefing) > safe_limit:
        return briefing[:safe_limit] + "..."
    return briefing


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Gera briefing diario em texto.")
    parser.add_argument("--daily", default=None, help="Caminho para JSON do daily.")
    parser.add_argument("--digest", default=None, help="Caminho para JSON do digest.")
    parser.add_argument("--triage", default=None, help="Caminho para JSON do triage.")
    parser.add_argument(
        "--budget-json",
        dest="budget",
        default=None,
        help="Caminho para JSON do budget.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=1200,
        help="Limite maximo de caracteres antes de truncar.",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Arquivo de saida UTF-8 opcional.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    paths = {
        "daily": args.daily,
        "digest": args.digest,
        "triage": args.triage,
        "budget": args.budget,
    }
    reports = load_reports(paths)
    briefing = compose(reports, limit=args.limit)
    if args.out:
        Path(args.out).write_text(briefing, encoding="utf-8")
    print(briefing)


if __name__ == "__main__":
    main()
