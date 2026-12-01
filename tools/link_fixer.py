# link_fixer.py
import argparse
import json
import re
import shutil
import sys
from difflib import SequenceMatcher
from pathlib import Path


def load_index(path) -> dict:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"Index not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def _stems(notes: list) -> tuple[list[str], dict[str, str]]:
    seen = set()
    ordered = []
    orig = {}
    for n in notes:
        p = n.get("path")
        if not p:
            continue
        stem_orig = Path(p).stem
        stem_low = stem_orig.lower()
        if stem_low not in seen:
            seen.add(stem_low)
            ordered.append(stem_low)
            orig[stem_low] = stem_orig
    return sorted(ordered), orig


def plan_fixes(index: dict, min_ratio: float = 0.84) -> dict:
    notes = index.get("notes", [])
    stems, stem_orig = _stems(notes)
    items = []
    notes_with_broken = 0
    total_broken = 0

    for note in notes:
        broken_links = list(dict.fromkeys(note.get("broken_links", [])))
        if not broken_links:
            continue
        notes_with_broken += 1
        total_broken += len(broken_links)
        note_path = note.get("path", "")
        for link in broken_links:
            best_stem = None
            best_ratio = -1.0
            link_low = str(link).lower()
            for stem in stems:
                ratio = SequenceMatcher(None, link_low, stem).ratio()
                if ratio > best_ratio:
                    best_ratio = ratio
                    best_stem = stem
            if best_stem is not None and best_ratio >= min_ratio:
                items.append({
                    "note": note_path,
                    "broken": link,
                    "target": stem_orig.get(best_stem, best_stem),
                    "ratio": float(best_ratio),
                })

    items.sort(key=lambda x: (x["note"], x["broken"]))
    planned = len(items)
    return {
        "items": items,
        "summary": {
            "notes": notes_with_broken,
            "broken": total_broken,
            "planned": planned,
            "skipped": total_broken - planned,
        },
    }


def apply_plan(plan: dict, root, backup_dir=None, dry_run: bool = False) -> dict:
    root_path = Path(root)
    backup_path = Path(backup_dir) if backup_dir is not None else None
    entries = plan.get("items")
    if entries is None:
        entries = plan.get("suggestions", [])

    by_note: dict[str, dict[str, str]] = {}
    for item in entries:
        note = item.get("note")
        broken = item.get("broken")
        target = item.get("target")
        if not note or broken is None or target is None:
            continue
        by_note.setdefault(note, {})[str(broken)] = str(target)

    changed = []
    for rel_path in sorted(by_note.keys()):
        replacements = by_note[rel_path]
        file_path = root_path / rel_path
        if not file_path.is_file():
            continue
        original = file_path.read_text(encoding="utf-8")
        updated = original
        for broken, target in replacements.items():
            pattern = re.compile(r"\[\[" + re.escape(broken) + r"(\|[^\]]+)?\]\]")
            updated = pattern.sub(lambda m, t=target: f"[[{t}{m.group(1) or ''}]]", updated)
        if updated != original:
            changed.append(rel_path)
            if not dry_run:
                if backup_path is not None:
                    dest = backup_path / rel_path
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(file_path, dest)
                file_path.write_text(updated, encoding="utf-8")

    changed.sort()
    return {
        "changed": changed,
        "count": len(changed),
        "dry_run": bool(dry_run),
        "backup_dir": str(backup_path) if backup_path is not None else None,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Plan and apply safe wikilink fixes.")
    parser.add_argument("index", help="Path to vault_index JSON")
    parser.add_argument("--root", default=None, help="Vault root (default: index parent)")
    parser.add_argument("--min-ratio", type=float, default=0.84)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--backup-dir", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    index = load_index(args.index)
    plan = plan_fixes(index, min_ratio=args.min_ratio)

    if args.out:
        Path(args.out).write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.apply:
        root = args.root if args.root is not None else str(Path(args.index).resolve().parent)
        result = apply_plan(plan, root, backup_dir=args.backup_dir, dry_run=args.dry_run)
        sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
        return 0

    sys.stdout.write(json.dumps(plan["summary"], ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
