# daily_brief.py
import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any


def load_sources(paths: dict[str, str | Path | None]) -> dict[str, Any]:
    """Load JSON sources from the given mapping of source keys to file paths."""
    source_keys = ("daily", "digest", "triage", "budget")
    loaded_sources: dict[str, Any] = {}

    for key in source_keys:
        raw_path = paths.get(key)
        if not raw_path:
            loaded_sources[key] = {}
            continue

        file_path = Path(raw_path)
        if not file_path.is_file():
            raise FileNotFoundError(f"Source file not found: {file_path}")

        content = file_path.read_text(encoding="utf-8")
        loaded_sources[key] = json.loads(content)

    return loaded_sources


def _sanitize_text(value: Any) -> str:
    """Convert value to string and replace newlines with spaces."""
    if value is None:
        return ""
    return str(value).replace("\n", " ")


def _as_int(value: Any) -> int:
    """Coerce missing or non-numeric values to integer 0."""
    if value is None or isinstance(value, bool):
        return 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def compose(
    sources: dict[str, Any],
    budget: int = 1200,
    *,
    limit: int | None = None,
    section_limit: int = 3,
) -> str:
    """Compose a Markdown daily briefing from normalized source payloads."""
    char_budget = limit if limit is not None else budget

    daily = sources.get("daily") or {}
    digest = sources.get("digest") or {}
    triage = sources.get("triage") or {}
    context_budget = sources.get("budget") or {}

    brief_date = _sanitize_text(daily.get("date")).strip() or date.today().isoformat()

    raw_notes = daily.get("notes") if isinstance(daily.get("notes"), list) else []
    sorted_notes = sorted(
        (note for note in raw_notes if isinstance(note, dict)),
        key=lambda note: _as_int(note.get("words")),
        reverse=True,
    )

    vault_lines = [
        "## Vault",
        f"- {len(sorted_notes)} nota(s) modificadas",
    ]
    for note in sorted_notes[:section_limit]:
        title = _sanitize_text(note.get("title"))
        words = _as_int(note.get("words"))
        vault_lines.append(f"- {title} ({words} palavras)")

    digest_summary = (
        digest.get("summary") if isinstance(digest.get("summary"), dict) else {}
    )
    runs = _as_int(digest_summary.get("runs"))
    tests_passed = _as_int(digest_summary.get("tests_passed"))
    tests_failed = _as_int(digest_summary.get("tests_failed"))

    pipeline_lines = [
        "## Pipeline",
        f"- {runs} execucoes, {tests_passed} testes aprovados, {tests_failed} reprovados",
    ]

    raw_groups = (
        triage.get("groups") if isinstance(triage.get("groups"), list) else []
    )
    sorted_groups = sorted(
        (group for group in raw_groups if isinstance(group, dict)),
        key=lambda group: _as_int(group.get("count")),
        reverse=True,
    )

    erros_lines = ["## Erros"]
    if not sorted_groups:
        erros_lines.append("- nenhum erro agrupado")
    else:
        for group in sorted_groups[:section_limit]:
            count = _as_int(group.get("count"))
            signature = _sanitize_text(group.get("signature"))
            erros_lines.append(f"- {count}x {signature}")

    budget_summary = (
        context_budget.get("summary")
        if isinstance(context_budget.get("summary"), dict)
        else {}
    )
    flagged_total = _as_int(budget_summary.get("flagged"))

    raw_items = (
        context_budget.get("items")
        if isinstance(context_budget.get("items"), list)
        else []
    )
    flagged_items = sorted(
        (
            item
            for item in raw_items
            if isinstance(item, dict) and item.get("flag") is True
        ),
        key=lambda item: _as_int(item.get("tokens")),
        reverse=True,
    )

    contexto_lines = [
        "## Contexto",
        f"- {flagged_total} arquivo(s) acima do limite",
    ]
    for item in flagged_items[:section_limit]:
        item_path = _sanitize_text(item.get("path"))
        tokens = _as_int(item.get("tokens"))
        contexto_lines.append(f"- {item_path} ({tokens} tokens)")

    sections = [
        f"# Briefing {brief_date}",
        "\n".join(vault_lines),
        "\n".join(pipeline_lines),
        "\n".join(erros_lines),
        "\n".join(contexto_lines),
    ]
    rendered = "\n\n".join(sections)

    if char_budget >= 0 and len(rendered) > char_budget:
        return f"{rendered[:char_budget]}..."
    return rendered


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for daily_brief."""
    parser = argparse.ArgumentParser(description="Generate a daily briefing.")
    parser.add_argument("--daily", dest="daily", help="Path to daily JSON file.")
    parser.add_argument("--digest", dest="digest", help="Path to digest JSON file.")
    parser.add_argument("--triage", dest="triage", help="Path to triage JSON file.")
    parser.add_argument(
        "--budget-json",
        dest="budget_json",
        help="Path to budget JSON file.",
    )
    parser.add_argument(
        "--limit",
        dest="limit",
        type=int,
        default=20,
        help="Maximum notes and items per section (default: 20).",
    )
    parser.add_argument("--out", dest="out", help="Output file path (UTF-8).")
    return parser


def main(argv: list[str] | None = None) -> None:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    source_paths: dict[str, str | Path | None] = {
        "daily": args.daily,
        "digest": args.digest,
        "triage": args.triage,
        "budget": args.budget_json,
    }
    loaded_sources = load_sources(source_paths)
    briefing = compose(loaded_sources, section_limit=args.limit)

    if args.out:
        Path(args.out).write_text(briefing, encoding="utf-8")

    print(briefing)


if __name__ == "__main__":
    main()
