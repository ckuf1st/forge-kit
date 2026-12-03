# orphan_linker.py
import argparse
import json
import re
import shutil
import sys
from pathlib import Path


def load_index(path) -> dict:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def _norm_target(link: str) -> str:
    s = str(link).split("#", 1)[0]
    s = s.rsplit("/", 1)[-1]
    if s.lower().endswith(".md"):
        s = s[:-3]
    return s.strip().lower()


def _stem(path: str) -> str:
    base = str(path).rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    if base.lower().endswith(".md"):
        base = base[:-3]
    return base.lower()


def _tokens(note: dict) -> set[str]:
    parts = []
    title = note.get("title") or ""
    if isinstance(title, str):
        parts.append(title)
    tags = note.get("tags") or []
    if isinstance(tags, list):
        parts.extend(str(t) for t in tags)
    text = " ".join(parts).lower()
    toks = re.split(r"[^a-z0-9]+", text)
    return {t for t in toks if len(t) >= 2}


def find_orphans(index: dict) -> list[str]:
    notes = index.get("notes", [])
    incoming: dict[str, int] = {}
    for n in notes:
        outs = n.get("outgoing")
        if outs is None:
            outs = n.get("links", []) or []
        for out in outs or []:
            tgt = _norm_target(out)
            if tgt:
                incoming[tgt] = incoming.get(tgt, 0) + 1
    orphans = []
    for n in notes:
        path = str(n.get("path", ""))
        outgoing = n.get("outgoing")
        if outgoing is None:
            outgoing = n.get("links", []) or []
        outgoing = outgoing or []
        has_out = len(outgoing) > 0
        has_in = incoming.get(_stem(path), 0) > 0
        if not has_in and not has_out:
            orphans.append(path)
    return orphans


def suggest_links(index: dict, limit: int = 3, min_score: float = 0.2) -> dict:
    notes = index.get("notes", [])
    orphan_set = set(find_orphans(index))
    note_by_path = {str(n.get("path", "")): n for n in notes}

    suggestions = []
    suggested_count = 0
    pairs = 0

    for orphan_path in sorted(orphan_set):
        o_note = note_by_path.get(orphan_path, {})
        o_tokens = _tokens(o_note)
        cands = []
        for n in notes:
            p = str(n.get("path", ""))
            if p == orphan_path or p in orphan_set:
                continue
            t_tokens = _tokens(n)
            union = o_tokens | t_tokens
            score = (len(o_tokens & t_tokens) / len(union)) if union else 0.0
            if score >= min_score:
                cands.append({
                    "path": p,
                    "score": float(score),
                    "title": str(n.get("title", "")),
                })
        cands.sort(key=lambda x: (-x["score"], x["path"]))
        cands = cands[: max(0, int(limit))]
        if cands:
            suggested_count += 1
            pairs += len(cands)
        suggestions.append({"orphan": orphan_path, "candidates": cands})

    suggestions.sort(key=lambda x: x["orphan"])
    return {
        "suggestions": suggestions,
        "summary": {"orphans": len(orphan_set), "suggested": suggested_count, "pairs": pairs},
    }


def apply_suggestions(plan: dict, root, backup_dir=None, dry_run: bool = False) -> dict:
    root_path = Path(root)
    backup_path = Path(backup_dir) if backup_dir is not None else None
    changed = []

    for item in plan.get("suggestions", []):
        orphan = item.get("orphan")
        candidates = item.get("candidates", []) or []
        if not orphan or not candidates:
            continue
        file_path = root_path / str(orphan)
        if not file_path.is_file():
            continue
        original = file_path.read_text(encoding="utf-8")
        if "## Links relacionados" in original:
            continue
        stems = []
        for c in candidates:
            p = str(c.get("path", ""))
            base = p.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
            if base.lower().endswith(".md"):
                base = base[:-3]
            stems.append(base)
        block = "\n## Links relacionados\n" + "".join(f"- [[{s}]]\n" for s in stems)
        if not original.endswith("\n"):
            block = "\n" + block
        updated = original + block
        if updated != original:
            changed.append(str(orphan))
            if not dry_run:
                if backup_path is not None:
                    dest = backup_path / str(orphan)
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
    parser = argparse.ArgumentParser(description="Suggest links for orphan notes.")
    parser.add_argument("index")
    parser.add_argument("--root", default=None)
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--min-score", type=float, default=0.2)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--backup-dir", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    index = load_index(args.index)
    plan = suggest_links(index, limit=args.limit, min_score=args.min_score)
    if args.out:
        Path(args.out).write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.apply:
        root = args.root if args.root is not None else str(Path(args.index).resolve().parent)
        result = apply_suggestions(plan, root, backup_dir=args.backup_dir, dry_run=args.dry_run)
        sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
        return 0

    sys.stdout.write(json.dumps(plan["summary"], ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
