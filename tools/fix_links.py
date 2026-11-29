# fix_links.py
import argparse
import json
import re
from difflib import get_close_matches
from pathlib import Path


def suggest_fixes(index: dict, limit: int = 3) -> dict:
    notes = index.get("notes", [])
    stems = sorted({Path(n["path"]).stem.lower() for n in notes if "path" in n})

    suggestions = []
    notes_with_broken = 0
    total_broken = 0

    for note in notes:
        note_path = note["path"]
        broken_links = list(dict.fromkeys(note.get("broken_links", [])))
        if not broken_links:
            continue

        notes_with_broken += 1
        total_broken += len(broken_links)

        for link in broken_links:
            candidates = get_close_matches(link.lower(), stems, n=limit, cutoff=0.6)
            if candidates:
                suggestions.append(
                    {
                        "note": note_path,
                        "broken": link,
                        "candidates": candidates,
                    }
                )

    suggestions.sort(key=lambda item: (item["note"], item["broken"]))

    return {
        "suggestions": suggestions,
        "summary": {
            "notes": notes_with_broken,
            "broken": total_broken,
            "with_suggestion": len(suggestions),
        },
    }


def apply_suggestions(index: dict, mapping: dict, root) -> dict:
    root_path = Path(root)
    indexed_paths = {n["path"] for n in index.get("notes", []) if "path" in n}
    changed = []

    for rel_path, replacements in mapping.items():
        if rel_path not in indexed_paths or not replacements:
            continue

        file_path = root_path / rel_path
        if not file_path.is_file():
            continue

        original_text = file_path.read_text(encoding="utf-8")
        updated_text = original_text

        for broken, target in replacements.items():
            pattern = re.compile(r"\[\[" + re.escape(broken) + r"(\|[^\]]+)?\]\]")
            updated_text = pattern.sub(
                lambda m, t=target: f"[[{t}{m.group(1) or ''}]]",
                updated_text,
            )

        if updated_text != original_text:
            file_path.write_text(updated_text, encoding="utf-8")
            changed.append(rel_path)

    changed.sort()
    return {"changed": changed, "count": len(changed)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("index_file", help="Caminho para o arquivo JSON de índice")
    parser.add_argument("--limit", type=int, default=3, help="Limite de candidatos")
    parser.add_argument("--out", help="Arquivo de saída para sugestões completas")
    args = parser.parse_args()

    index_path = Path(args.index_file)
    if not index_path.is_file():
        raise FileNotFoundError(f"Arquivo de índice não encontrado: {index_path}")

    index_data = json.loads(index_path.read_text(encoding="utf-8"))
    result = suggest_fixes(index_data, limit=args.limit)

    if args.out:
        out_path = Path(args.out)
        out_path.write_text(
            json.dumps(result, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    print(json.dumps(result["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
