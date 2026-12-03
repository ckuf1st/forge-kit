# review_queue.py
import argparse
import json
import sys
from pathlib import Path


def load_json(path) -> dict:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def _norm_target(link: str) -> str:
    s = str(link)
    s = s.split("#", 1)[0]
    s = s.rsplit("/", 1)[-1]
    if s.lower().endswith(".md"):
        s = s[:-3]
    return s.strip().lower()


def _stem(path: str) -> str:
    base = str(path).rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    if base.lower().endswith(".md"):
        base = base[:-3]
    return base.lower()


def build_queue(index: dict, budget: dict | None = None, limit: int = 50) -> dict:
    notes = index.get("notes", [])
    # build incoming map
    incoming: dict[str, int] = {}
    for n in notes:
        for out in n.get("outgoing", []) or []:
            tgt = _norm_target(out)
            if tgt:
                incoming[tgt] = incoming.get(tgt, 0) + 1

    # budget flag map
    flagged = {}
    if isinstance(budget, dict):
        for item in budget.get("items", []) or []:
            p = item.get("path")
            if p and item.get("flag") is True:
                flagged[str(p)] = item.get("tokens", 0)

    queue = []
    by_type = {"broken_links": 0, "orphan": 0, "missing_tags": 0, "large_file": 0}

    for n in notes:
        path = str(n.get("path", ""))
        reasons = []
        score = 0

        broken = n.get("broken_links", []) or []
        if broken:
            w = 20 * len(broken)
            score += w
            reasons.append({"type": "broken_links", "detail": str(len(broken)), "weight": w})

        outgoing = n.get("outgoing")
        if outgoing is None:
            outgoing = n.get("links", []) or []
        outgoing = outgoing or []
        stem = _stem(path)
        has_in = incoming.get(stem, 0) > 0
        has_out = len(outgoing) > 0
        if (not has_in) and (not has_out):
            score += 15
            reasons.append({"type": "orphan", "detail": "sem links de entrada/saida", "weight": 15})

        tags = n.get("tags")
        if not tags:
            score += 10
            reasons.append({"type": "missing_tags", "detail": "tags ausentes", "weight": 10})

        if path in flagged:
            score += 10
            reasons.append({"type": "large_file", "detail": str(flagged[path]), "weight": 10})

        if score > 0:
            for r in reasons:
                t = r["type"]
                if t in by_type:
                    by_type[t] += 1
            queue.append({"path": path, "score": score, "reasons": reasons})

    queue.sort(key=lambda x: (-x["score"], x["path"]))
    queued = len(queue)
    limited = queue[: max(0, int(limit))]

    return {
        "items": limited,
        "summary": {
            "notes": len(notes),
            "queued": queued,
            "returned": len(limited),
            "by_type": by_type,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build a prioritized vault review queue.")
    parser.add_argument("index", help="vault_index JSON")
    parser.add_argument("--budget", default=None, help="context_budget JSON")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    index = load_json(args.index)
    budget = load_json(args.budget) if args.budget else None
    result = build_queue(index, budget=budget, limit=args.limit)

    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    sys.stdout.write(json.dumps(result["summary"], ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
