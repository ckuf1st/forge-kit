# vault_daily.py
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import time
from pathlib import Path

TAG_PATTERN = re.compile(r"(?<![A-Za-z0-9_])#([A-Za-z0-9_-]+)")


def _validate_date(date_str: str | None) -> str:
    if date_str is None:
        return datetime.date.today().isoformat()
    try:
        parsed = datetime.date.fromisoformat(date_str)
    except ValueError as exc:
        raise ValueError(f"Data invalida: {date_str}") from exc
    if parsed.isoformat() != date_str:
        raise ValueError(f"Data invalida: {date_str}")
    return date_str


def _strip_quotes(value: str) -> str:
    cleaned = value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ('"', "'"):
        return cleaned[1:-1].strip()
    return cleaned


def _parse_frontmatter_tags(raw_value: str) -> list[str]:
    cleaned = raw_value.strip()
    if cleaned.startswith("[") and cleaned.endswith("]"):
        cleaned = cleaned[1:-1]
    parsed_tags: list[str] = []
    for part in cleaned.split(","):
        tag = _strip_quotes(part).lstrip("#").strip().lower()
        if tag:
            parsed_tags.append(tag)
    return parsed_tags


def _parse_frontmatter(text: str) -> tuple[str | None, list[str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, [], text

    end_index: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() in ("---", "..."):
            end_index = idx
            break

    if end_index is None:
        return None, [], text

    fm_title: str | None = None
    fm_tags: list[str] = []
    fm_lines = lines[1:end_index]
    idx = 0

    while idx < len(fm_lines):
        stripped = fm_lines[idx].strip()
        if stripped.startswith("title:"):
            raw_title = _strip_quotes(stripped[len("title:") :])
            if raw_title:
                fm_title = raw_title
        elif stripped.startswith("tags:"):
            raw_tags = stripped[len("tags:") :].strip()
            if raw_tags:
                fm_tags.extend(_parse_frontmatter_tags(raw_tags))
            else:
                next_idx = idx + 1
                while next_idx < len(fm_lines):
                    next_line = fm_lines[next_idx]
                    next_stripped = next_line.strip()
                    if next_line.startswith((" ", "\t")) and next_stripped.startswith("-"):
                        item = _strip_quotes(next_stripped[1:]).lstrip("#").strip().lower()
                        if item:
                            fm_tags.append(item)
                        next_idx += 1
                    else:
                        break
                idx = next_idx - 1
        idx += 1

    body = "\n".join(lines[end_index + 1 :])
    return fm_title, fm_tags, body


def _extract_heading(body: str) -> str | None:
    in_fence = False
    for line in body.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if stripped.startswith("# ") and not stripped.startswith("##"):
            heading = stripped[2:].strip()
            if heading:
                return heading
    return None


def _extract_body_tags(body: str) -> list[str]:
    in_fence = False
    found_tags: list[str] = []
    for line in body.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or stripped.startswith("#"):
            continue
        for match in TAG_PATTERN.finditer(line):
            found_tags.append(match.group(1).lower())
    return found_tags


def collect(root: str | os.PathLike[str], date: str | None = None, limit: int = 20) -> dict:
    root_path = Path(root)
    if not root_path.exists():
        raise FileNotFoundError(f"Diretorio nao encontrado: {root}")
    if not root_path.is_dir():
        raise NotADirectoryError(f"Nao e um diretorio: {root}")

    target_date = _validate_date(date)
    matched_notes: list[dict] = []

    for current_dir, dir_names, file_names in os.walk(root_path):
        dir_names[:] = [
            name for name in dir_names if not name.startswith(".") and name != "node_modules"
        ]
        for file_name in file_names:
            if file_name.startswith(".") or not file_name.endswith(".md"):
                continue

            full_path = Path(current_dir) / file_name
            try:
                stat_info = full_path.stat()
            except OSError:
                continue

            local_mod = time.localtime(stat_info.st_mtime)
            mod_date = f"{local_mod.tm_year:04d}-{local_mod.tm_mon:02d}-{local_mod.tm_mday:02d}"
            if mod_date != target_date:
                continue

            with full_path.open("r", encoding="utf-8", errors="replace") as handle:
                raw_content = handle.read(4000)

            fm_title, fm_tags, body = _parse_frontmatter(raw_content)
            title = fm_title or _extract_heading(body) or full_path.stem
            combined_tags = sorted(set(fm_tags) | set(_extract_body_tags(body)))
            tokens = body.split()
            word_count = len(tokens)
            preview = " ".join(tokens)[:160]
            rel_path = full_path.relative_to(root_path).as_posix()

            matched_notes.append(
                {
                    "path": rel_path,
                    "title": title,
                    "tags": combined_tags,
                    "words": word_count,
                    "preview": preview,
                }
            )

    total_files = len(matched_notes)
    matched_notes.sort(key=lambda item: item["words"], reverse=True)
    limited_notes = matched_notes[: max(limit, 0)]

    total_words = sum(item["words"] for item in limited_notes)
    distinct_tags = {tag for item in limited_notes for tag in item["tags"]}

    return {
        "date": target_date,
        "notes": limited_notes,
        "summary": {
            "files": total_files,
            "words": total_words,
            "tags": len(distinct_tags),
        },
    }


def brief(result: dict, budget: int = 800) -> str:
    summary = result.get("summary", {})
    lines = [
        f"# Resumo {result.get('date', '')}",
        (
            f"Arquivos: {summary.get('files', 0)} | "
            f"Palavras: {summary.get('words', 0)} | "
            f"Tags: {summary.get('tags', 0)}"
        ),
    ]

    for note in result.get("notes", [])[:8]:
        tags_str = ", ".join(note.get("tags", []))
        lines.append(
            f"- **{note.get('title', '')}** ({note.get('words', 0)}) "
            f"[{tags_str}] - {note.get('preview', '')}"
        )

    rendered = "\n".join(lines)
    if budget < 0:
        return ""
    if len(rendered) <= budget:
        return rendered
    if budget <= 3:
        return "." * budget
    return rendered[: budget - 3] + "..."


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Resumo diario de notas Markdown.")
    parser.add_argument("root", help="Diretorio raiz do vault.")
    parser.add_argument("--date", default=None, help="Data alvo no formato AAAA-MM-DD.")
    parser.add_argument("--limit", type=int, default=20, help="Limite maximo de notas.")
    parser.add_argument("--budget", type=int, default=800, help="Limite de caracteres do resumo.")
    parser.add_argument("--out", default=None, help="Arquivo JSON de saida.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    collected = collect(args.root, date=args.date, limit=args.limit)

    if args.out:
        out_path = Path(args.out)
        with out_path.open("w", encoding="utf-8") as handle:
            json.dump(collected, handle, indent=2, ensure_ascii=False)

    print(brief(collected, budget=args.budget))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
