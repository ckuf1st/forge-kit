# comment_reviewer.py
import json
import os
import re
import sys

_TODO_RE = re.compile(r"(?<![A-Za-z0-9_])(TODO|FIXME|HACK|XXX)(?![A-Za-z0-9_])", re.IGNORECASE)
_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\s*=")
_CODE_PREFIXES = (
    "def ", "class ", "import ", "from ", "return ", "if ", "for ",
    "while ", "try:", "except", "raise ", "print(",
)


def _classify(content: str):
    kinds = []
    if _TODO_RE.search(content):
        kinds.append("todo")
    if content == "":
        kinds.append("empty")
    else:
        is_code = False
        if content.startswith(_CODE_PREFIXES) or _ASSIGN_RE.match(content):
            is_code = True
        if is_code and "todo" not in kinds:
            kinds.append("commented_code")
    return kinds


def scan_text(text: str, path: str = "<memory>") -> list[dict]:
    findings = []
    seen = set()
    for lineno, line in enumerate(text.splitlines(), start=1):
        idx = line.find("#")
        if idx == -1:
            continue
        content = line[idx + 1:].strip()
        for kind in _classify(content):
            key = (path, kind, content)
            if key in seen:
                continue
            seen.add(key)
            findings.append(
                {"path": path, "line": lineno, "kind": kind, "text": content}
            )
    findings.sort(key=lambda f: (f["path"], f["line"], f["kind"], f["text"]))
    return findings


def scan_file(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    return scan_text(text, path)


def scan_paths(paths: list[str]) -> dict:
    files = 0
    findings = []
    for p in paths:
        if not os.path.isfile(p):
            continue
        files += 1
        findings.extend(scan_file(p))
    summary = {"total": len(findings), "todo": 0, "empty": 0, "commented_code": 0}
    for f in findings:
        summary[f["kind"]] = summary.get(f["kind"], 0) + 1
    return {"files": files, "findings": findings, "summary": summary}


def main(argv: list[str]) -> int:
    args = []
    out_file = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--out":
            if i + 1 >= len(argv):
                print("usage: comment_reviewer.py PATH [PATH ...] [--out FILE.json]", file=sys.stderr)
                return 2
            out_file = argv[i + 1]
            i += 2
            continue
        args.append(a)
        i += 1
    if not args:
        print("usage: comment_reviewer.py PATH [PATH ...] [--out FILE.json]", file=sys.stderr)
        return 2
    result = scan_paths(args)
    if out_file:
        with open(out_file, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
    print(json.dumps(result["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))