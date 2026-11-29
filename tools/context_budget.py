# context_budget.py
import argparse
import json
from pathlib import Path

ALLOWED_EXTENSIONS = {".txt", ".md", ".py", ".json"}
IGNORED_DIRS = {"node_modules"}


def estimate(text: str) -> int:
    return (len(text) + 3) // 4


def _should_ignore(rel_parts: tuple[str, ...]) -> bool:
    for part in rel_parts:
        if part.startswith(".") or part in IGNORED_DIRS:
            return True
    return False


def _analyze_file(file_path: Path, rel_str: str, limit: int) -> dict:
    text = file_path.read_text(encoding="utf-8")
    text = text.removesuffix("\n")
    chars = len(text)
    tokens = estimate(text)
    lines = len(text.splitlines())
    return {
        "path": rel_str,
        "chars": chars,
        "tokens": tokens,
        "lines": lines,
        "flag": tokens > limit,
    }


def analyze(path: str | Path, limit: int = 2000) -> dict:
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"Path not found: {path}")

    items: list[dict] = []

    if target.is_file():
        if target.suffix.lower() in ALLOWED_EXTENSIONS:
            items.append(_analyze_file(target, target.name, limit))
    elif target.is_dir():
        for entry in target.rglob("*"):
            if not entry.is_file():
                continue
            rel_path = entry.relative_to(target)
            if _should_ignore(rel_path.parts):
                continue
            if entry.suffix.lower() not in ALLOWED_EXTENSIONS:
                continue
            items.append(_analyze_file(entry, rel_path.as_posix(), limit))

    items.sort(key=lambda item: item["tokens"], reverse=True)

    summary = {
        "files": len(items),
        "tokens": sum(item["tokens"] for item in items),
        "flagged": sum(1 for item in items if item["flag"]),
    }

    return {"items": items, "summary": summary}


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze context token budget.")
    parser.add_argument("path", help="File or directory path to analyze")
    parser.add_argument(
        "--limit",
        type=int,
        default=2000,
        help="Token limit threshold per file (default: 2000)",
    )
    parser.add_argument(
        "--out",
        type=str,
        default=None,
        help="Optional output JSON file path for full results",
    )

    args = parser.parse_args()
    result = analyze(args.path, limit=args.limit)

    if args.out:
        out_path = Path(args.out)
        out_path.write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    print(json.dumps(result["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
