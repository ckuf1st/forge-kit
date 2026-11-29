# context_slim.py
import argparse
import json
import os
import re
from pathlib import Path

_LINK_RE = re.compile(r"\[\[[^\]]*\]\]")


def _estimate_tokens(text: str) -> int:
    return (len(text) + 3) // 4


def _is_fence(line: str) -> bool:
    return line.lstrip().startswith("```")


def slim(text: str) -> str:
    if not text:
        return ""

    lines = text.splitlines()
    out: list[str] = []
    in_code = False
    blank_streak = 0

    for line in lines:
        if _is_fence(line):
            in_code = not in_code
            blank_streak = 0
            out.append(line.rstrip() if not in_code else line)
            continue

        if in_code:
            out.append(line)
            blank_streak = 0
        else:
            cleaned = line.rstrip()
            if cleaned == "":
                blank_streak += 1
                if blank_streak <= 1:
                    out.append("")
            else:
                blank_streak = 0
                out.append(cleaned)

    while out and out[-1] == "":
        out.pop()

    if not out:
        return ""

    return "\n".join(out) + "\n"


def _extract_headings_and_code(text: str) -> tuple[list[str], str]:
    headings: list[str] = []
    code_lines: list[str] = []
    in_code = False

    for line in text.splitlines():
        if _is_fence(line):
            in_code = not in_code
            continue
        if in_code:
            code_lines.append(line)
        else:
            stripped = line.rstrip()
            if stripped.startswith("#"):
                headings.append(stripped)

    return headings, "\n".join(code_lines)


def verify(original: str, result: str) -> dict:
    orig_headings, orig_code = _extract_headings_and_code(original)
    res_headings, res_code = _extract_headings_and_code(result)

    headings_ok = orig_headings == res_headings
    links_ok = _LINK_RE.findall(original) == _LINK_RE.findall(result)
    code_ok = orig_code == res_code
    words_ok = original.split() == result.split()

    return {
        "ok": headings_ok and links_ok and code_ok and words_ok,
        "headings": headings_ok,
        "links": links_ok,
        "code_blocks": code_ok,
        "words": words_ok,
    }


def analyze(original: str, result: str) -> dict:
    chars_before = len(original)
    chars_after = len(result)
    tokens_before = _estimate_tokens(original)
    tokens_after = _estimate_tokens(result)
    saved_tokens = tokens_before - tokens_after
    saved_pct = round((saved_tokens / tokens_before * 100.0), 1) if tokens_before > 0 else 0.0

    return {
        "chars_before": chars_before,
        "chars_after": chars_after,
        "tokens_before": tokens_before,
        "tokens_after": tokens_after,
        "saved_tokens": saved_tokens,
        "saved_pct": saved_pct,
    }


def slim_file(path, dry_run: bool = True) -> dict:
    p = Path(path)
    if not p.exists() or not p.is_file():
        raise FileNotFoundError(str(p))

    original = p.read_text(encoding="utf-8")
    result = slim(original)
    ver = verify(original, result)
    stats = analyze(original, result)
    changed = original != result

    if not dry_run and changed:
        p.write_text(result, encoding="utf-8", newline="")

    return {
        **stats,
        "path": str(p),
        "changed": changed,
        "ok": ver["ok"],
    }


def _collect_files(target: Path) -> list[Path]:
    if not target.exists():
        raise FileNotFoundError(str(target))
    if target.is_file():
        return [target]

    collected: list[Path] = []
    for root, dirs, files in os.walk(target):
        dirs[:] = [
            d for d in dirs if not d.startswith(".") and d != "node_modules"
        ]
        for fname in files:
            if fname.startswith("."):
                continue
            ext = os.path.splitext(fname)[1].lower()
            if ext in {".md", ".txt"}:
                collected.append(Path(root) / fname)

    collected.sort(key=lambda p: str(p))
    return collected


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="context_slim.py")
    parser.add_argument("path", help="Arquivo ou diretorio alvo")
    parser.add_argument("--apply", action="store_true", help="Aplica as alteracoes nos arquivos")
    parser.add_argument("--out", dest="out_file", default=None, help="Arquivo JSON de relatorio")
    parser.add_argument("--limit", type=int, default=None, help="Numero maximo de arquivos")

    args = parser.parse_args(argv)
    target = Path(args.path)
    files = _collect_files(target)

    if args.limit is not None:
        files = files[: max(0, args.limit)]

    results: list[dict] = []
    total_tokens_before = 0
    total_tokens_after = 0
    changed_count = 0
    unsafe_count = 0

    for f in files:
        item = slim_file(f, dry_run=not args.apply)
        results.append(item)
        total_tokens_before += item["tokens_before"]
        total_tokens_after += item["tokens_after"]
        if item["changed"]:
            changed_count += 1
        if not item["ok"]:
            unsafe_count += 1

    saved_tokens = total_tokens_before - total_tokens_after
    saved_pct = (
        round((saved_tokens / total_tokens_before * 100.0), 1)
        if total_tokens_before > 0
        else 0.0
    )

    summary = {
        "files": len(results),
        "tokens_before": total_tokens_before,
        "tokens_after": total_tokens_after,
        "saved_tokens": saved_tokens,
        "saved_pct": saved_pct,
        "changed": changed_count,
        "unsafe": unsafe_count,
    }

    if args.out_file:
        report = {
            "summary": summary,
            "files": results,
        }
        Path(args.out_file).write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
