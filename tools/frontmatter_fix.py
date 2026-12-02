# frontmatter_fix.py
import argparse
import json
import re
import sys
from pathlib import Path


def _strip_quotes(value: str) -> str:
    if len(value) >= 2 and ((value[0] == value[-1] == '"') or (value[0] == value[-1] == "'")):
        return value[1:-1]
    return value


def _parse_scalar(raw: str):
    raw = raw.strip()
    if raw == "":
        return ""
    # inline list: [a, b]
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        if inner == "":
            return []
        parts = [p.strip() for p in inner.split(",")]
        return [_strip_quotes(p) for p in parts if p.strip() != ""]
    # comma-separated tags: a, b, c (only when comma present)
    if "," in raw:
        parts = [p.strip() for p in raw.split(",")]
        return [_strip_quotes(p) for p in parts]
    return _strip_quotes(raw)


def parse_frontmatter(text: str) -> tuple[dict, str]:
    m = re.match(r'^---\r?\n', text)
    if not m:
        return {}, text
    rest = text[m.end():]
    # find closing ---
    close = re.search(r'^---\r?\n?', rest, re.MULTILINE)
    if not close:
        return {}, text
    block = rest[:close.start()]
    body = rest[close.end():]

    fm: dict = {}
    current_list_key = None
    for raw_line in block.splitlines():
        # list item
        lm = re.match(r'^[ \t]+-\s*(.*)$', raw_line)
        if lm and current_list_key is not None:
            item = _strip_quotes(lm.group(1).strip())
            if not isinstance(fm.get(current_list_key), list):
                fm[current_list_key] = []
            fm[current_list_key].append(item)
            continue

        # key: value
        km = re.match(r'^([A-Za-z0-9_-]+)\s*:\s*(.*)$', raw_line)
        if km:
            key = km.group(1)
            raw_val = km.group(2)
            if raw_val.strip() == "":
                # may be start of list or empty
                fm[key] = ""
                current_list_key = key
            else:
                fm[key] = _parse_scalar(raw_val)
                current_list_key = None
            continue

        # anything else resets list context
        if raw_line.strip() == "":
            continue
        current_list_key = None

    # convert keys that remained "" but collected list items? no, we set list on append
    # if a key was set to "" and then got list items, it's now a list - ok
    # if a key was set to "" and never got list items, stays ""
    return fm, body


def _normalize_value(v):
    if v is None:
        return None
    if isinstance(v, list):
        out = []
        seen = set()
        for item in v:
            if item is None:
                continue
            s = str(item).strip()
            if s == "":
                continue
            if s not in seen:
                seen.add(s)
                out.append(s)
        return out
    if isinstance(v, str):
        # tags may come as comma string
        return v.strip()
    if isinstance(v, (int, float, bool)):
        return v
    if isinstance(v, dict):
        return v if v else {}
    return str(v).strip()


def normalize_frontmatter(fm: dict) -> dict:
    out = {}
    for k, v in fm.items():
        val = v
        # special handling for tags
        if k == "tags":
            if isinstance(val, str):
                parts = [p.strip() for p in val.split(",")]
                val = parts
            if isinstance(val, list):
                norm = []
                seen = set()
                for item in val:
                    s = str(item).strip() if item is not None else ""
                    if s == "" or s in seen:
                        continue
                    seen.add(s)
                    norm.append(s)
                val = norm
            else:
                val = _normalize_value(val)
        else:
            val = _normalize_value(val)

        # remove empty
        if val is None or val == "" or val == [] or val == {}:
            continue
        out[k] = val
    return out


def render_frontmatter(fm: dict) -> str:
    if not fm:
        return ""
    lines = ["---"]
    for k, v in fm.items():
        if isinstance(v, list):
            lines.append(f"{k}:")
            for item in v:
                lines.append(f"  - {item}")
        else:
            lines.append(f"{k}: {v}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def fix_file(path, apply: bool = False) -> dict:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {p}")
    text = p.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)
    before_keys = list(fm.keys())
    norm = normalize_frontmatter(fm)
    after_keys = list(norm.keys())

    new_text = render_frontmatter(norm) + body if norm else body
    # If original had frontmatter and became empty, we already have body
    # Also handle case where original had no frontmatter: new_text == body == text
    changed = new_text != text

    if apply and changed:
        p.write_text(new_text, encoding="utf-8")

    return {
        "path": str(p),
        "changed": changed,
        "before_keys": before_keys,
        "after_keys": after_keys,
    }


def fix_directory(root, apply: bool = False) -> dict:
    root_path = Path(root)
    if not root_path.exists():
        raise FileNotFoundError(f"Directory not found: {root_path}")
    files = sorted(root_path.rglob("*.md"))
    items = []
    changed_count = 0
    for f in files:
        r = fix_file(f, apply=apply)
        items.append(r)
        if r["changed"]:
            changed_count += 1
    return {"files": len(items), "changed": changed_count, "items": items}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Normalize Markdown frontmatter.")
    parser.add_argument("path", help="File or directory")
    parser.add_argument("--apply", action="store_true", help="Write changes")
    parser.add_argument("--out", default=None, help="Write full JSON result")
    args = parser.parse_args(argv)

    target = Path(args.path)
    if not target.exists():
        raise FileNotFoundError(f"Path not found: {target}")

    if target.is_dir():
        result = fix_directory(target, apply=args.apply)
        summary = {"files": result["files"], "changed": result["changed"]}
    else:
        result = fix_file(target, apply=args.apply)
        summary = {"path": result["path"], "changed": result["changed"]}

    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    sys.stdout.write(json.dumps(summary, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
