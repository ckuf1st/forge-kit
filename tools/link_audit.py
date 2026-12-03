# link_audit.py
import argparse
import json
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
    return base.strip().lower()


def audit(index: dict) -> dict:
    notes = index.get("notes", [])
    # map stem -> [paths]
    stem_to_paths: dict[str, list[str]] = {}
    for n in notes:
        p = str(n.get("path", ""))
        st = _stem(p)
        stem_to_paths.setdefault(st, []).append(p)
    for k in stem_to_paths:
        stem_to_paths[k] = sorted(set(stem_to_paths[k]))

    broken = []
    self_link = []
    ambiguous = []
    outside_vault = []

    seen_broken = set()
    seen_self = set()
    seen_amb = set()
    seen_out = set()

    for n in notes:
        note_path = str(n.get("path", ""))
        note_stem = _stem(note_path)

        for bl in n.get("broken_links", []) or []:
            key = (note_path, str(bl))
            if key in seen_broken:
                continue
            seen_broken.add(key)
            broken.append({"note": note_path, "link": str(bl)})

        outs = n.get("outgoing")
        if outs is None:
            outs = n.get("links", []) or []
        for out in outs or []:
            out_s = str(out)
            # outside vault
            if out_s.startswith(("http://", "https://", "mailto:", "/")):
                key = (note_path, out_s)
                if key not in seen_out:
                    seen_out.add(key)
                    outside_vault.append({"note": note_path, "link": out_s})
                continue

            tgt = _norm_target(out_s)
            if not tgt:
                continue

            # self link
            if tgt == note_stem:
                key = (note_path, out_s)
                if key not in seen_self:
                    seen_self.add(key)
                    self_link.append({"note": note_path, "link": out_s})

            # ambiguous
            candidates = stem_to_paths.get(tgt, [])
            if len(candidates) > 1:
                key = (note_path, out_s)
                if key not in seen_amb:
                    seen_amb.add(key)
                    ambiguous.append({"note": note_path, "link": out_s, "candidates": list(candidates)})

    broken.sort(key=lambda x: (x["note"], x["link"]))
    self_link.sort(key=lambda x: (x["note"], x["link"]))
    ambiguous.sort(key=lambda x: (x["note"], x["link"]))
    outside_vault.sort(key=lambda x: (x["note"], x["link"]))

    return {
        "broken": broken,
        "self_link": self_link,
        "ambiguous": ambiguous,
        "outside_vault": outside_vault,
        "summary": {
            "notes": len(notes),
            "broken": len(broken),
            "self_link": len(self_link),
            "ambiguous": len(ambiguous),
            "outside_vault": len(outside_vault),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit wikilinks in a vault index.")
    parser.add_argument("index", help="vault_index JSON")
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    index = load_index(args.index)
    result = audit(index)
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    sys.stdout.write(json.dumps(result["summary"], ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
