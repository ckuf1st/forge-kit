# vault_index.py
import argparse
import json
import os
import re
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

# Proibi [ e ] dentro do alvo: isso impede que uma captura atravesse outros
# wikilinks e vire uma string multilinha sem sentido.
_WIKILINK_RE = re.compile(r"\[\[([^\[\]]+?)\]\]")
_HASHTAG_RE = re.compile(r"(?:^|(?<=\s))#([A-Za-z][A-Za-z0-9_\-/]*)")
_HEADING_RE = re.compile(r"^#\s+(.+?)\s*$")


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break

    if end_idx is None:
        return {}, text

    meta = {}
    for line in lines[1:end_idx]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]
        if key:
            meta[key] = value

    body = "\n".join(lines[end_idx + 1 :])
    return meta, body


def _parse_frontmatter_tags(raw: str | None) -> list[str]:
    if not raw:
        return []
    val = raw.strip()
    if val.startswith("[") and val.endswith("]"):
        val = val[1:-1]
    tags: list[str] = []
    for item in val.split(","):
        cleaned = item.strip().strip('"').strip("'").lstrip("#").strip()
        if cleaned and cleaned[0].isalpha():
            tags.append(cleaned.lower())
    return tags


def _extract_title(meta: dict, body: str, fallback_stem: str) -> str:
    if meta.get("title"):
        return str(meta["title"]).strip()

    in_fence = False
    for line in body.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(stripped)
        if match:
            return match.group(1).strip()

    return fallback_stem


def _extract_body_tags(body: str) -> list[str]:
    tags: list[str] = []
    in_fence = False
    for line in body.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if line.startswith("#"):
            continue
        for match in _HASHTAG_RE.finditer(line):
            tag = match.group(1).strip().lower()
            if tag:
                tags.append(tag)
    return tags


def _extract_links(body: str) -> list[str]:
    links: set[str] = set()
    for match in _WIKILINK_RE.finditer(body):
        # O alias vem depois de | (ou \| no Obsidian); o alvo e a primeira parte.
        target = match.group(1).split("|", 1)[0].rstrip("\\").strip()
        if target:
            links.add(target)
    return sorted(links)


def _should_ignore(rel_parts: tuple[str, ...], extra_excludes: set[str]) -> bool:
    for part in rel_parts:
        if part.startswith(".") or part == "node_modules" or part in extra_excludes:
            return True
    return False


def _iter_markdown_files(root_path: Path, extra_excludes: set[str]) -> list[Path]:
    md_files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root_path):
        rel_dir = Path(dirpath).relative_to(root_path)
        rel_parts = rel_dir.parts

        if _should_ignore(rel_parts, extra_excludes):
            dirnames[:] = []
            continue

        dirnames[:] = [
            d
            for d in dirnames
            if not d.startswith(".") and d != "node_modules" and d not in extra_excludes
        ]

        for fname in filenames:
            if fname.startswith(".") or fname in extra_excludes:
                continue
            if fname.lower().endswith(".md"):
                md_files.append(Path(dirpath) / fname)

    return md_files


def index_vault(root: str | Path, exclude: Iterable[str] | None = None) -> dict:
    root_path = Path(root)
    if not root_path.exists():
        raise FileNotFoundError(f"Vault directory not found: {root}")
    if not root_path.is_dir():
        raise NotADirectoryError(f"Path is not a directory: {root}")

    extra_excludes: set[str] = set(exclude) if exclude else set()
    md_files = _iter_markdown_files(root_path, extra_excludes)

    valid_stems: set[str] = {p.stem.lower() for p in md_files}
    raw_notes = []
    tag_counter: Counter = Counter()
    total_words = 0

    for file_path in md_files:
        rel_posix = file_path.relative_to(root_path).as_posix()
        content = file_path.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(content)

        title = _extract_title(meta, body, file_path.stem)
        fm_tags = _parse_frontmatter_tags(meta.get("tags"))
        body_tags = _extract_body_tags(body)
        tags = sorted(set(fm_tags) | set(body_tags))

        for t in tags:
            tag_counter[t] += 1

        links = _extract_links(body)
        words = len(body.split())
        total_words += words

        raw_notes.append(
            {
                "path": rel_posix,
                "title": title,
                "tags": tags,
                "links": links,
                "words": words,
            }
        )

    raw_notes.sort(key=lambda n: n["path"])

    notes = []
    total_broken_links = 0
    for item in raw_notes:
        # Wikilinks podem vir com caminho e ancora: [[Pasta/Nota#secao|Alias]].
        # O alvo efetivo e o ultimo componente, sem ancora.
        broken = sorted(
            {
                lnk
                for lnk in item["links"]
                if lnk.split("#", 1)[0].rsplit("/", 1)[-1].strip().lower()
                not in valid_stems
            }
        )
        total_broken_links += len(broken)
        notes.append(
            {
                "path": item["path"],
                "title": item["title"],
                "tags": item["tags"],
                "links": item["links"],
                "broken_links": broken,
                "words": item["words"],
            }
        )

    all_tags = {k: tag_counter[k] for k in sorted(tag_counter)}
    summary = {
        "total_notes": len(notes),
        "broken_links": total_broken_links,
        "total_words": total_words,
    }

    return {
        "notes": notes,
        "summary": summary,
        "all_tags": all_tags,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Index a Markdown vault.")
    parser.add_argument("root", help="Path to the vault root directory")
    parser.add_argument("--out", dest="out_file", help="Output JSON file path")
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Component name to ignore (repeatable)",
    )
    args = parser.parse_args(argv)

    result = index_vault(args.root, exclude=args.exclude)

    if args.out_file:
        out_path = Path(args.out_file)
        out_path.write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    print(json.dumps(result["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
