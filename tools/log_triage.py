# log_triage.py
import argparse
import json
import re
from pathlib import Path

_TIMESTAMP_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?\b")
_PATH_RE = re.compile(r"(?:(?<!\S)/[^\s\"'<>|]+|[a-zA-Z]:\\[^\s\"'<>|]*)")
_HEX_RE = re.compile(r"\b0x[0-9a-fA-F]+\b")
_NUMBER_RE = re.compile(r"(?<![a-zA-Z0-9_])\d+(?:\.\d+)?(?![a-zA-Z0-9_])")
_WHITESPACE_RE = re.compile(r"\s+")
_SEVERITY_RE = re.compile(
    r"\b(?:error|warn|warning|failed|exception|traceback|critical)\b",
    re.IGNORECASE,
)


def signature(line: str) -> str:
    text = _TIMESTAMP_RE.sub(" ", line)
    text = _PATH_RE.sub(" ", text)
    text = _HEX_RE.sub(" ", text)
    text = _NUMBER_RE.sub(" ", text)
    text = text.lower()
    return _WHITESPACE_RE.sub(" ", text).strip()


def triage(text: str, top: int = 5) -> dict:
    lines = text.splitlines()
    total_lines = len(lines)
    matched = 0
    buckets: dict[str, dict[str, object]] = {}

    for raw_line in lines:
        if not _SEVERITY_RE.search(raw_line):
            continue
        matched += 1
        sig = signature(raw_line)
        if sig not in buckets:
            buckets[sig] = {
                "signature": sig,
                "count": 1,
                "example": raw_line.strip(),
            }
        else:
            buckets[sig]["count"] = int(buckets[sig]["count"]) + 1

    ordered = sorted(
        buckets.values(),
        key=lambda item: (-int(item["count"]), str(item["signature"])),
    )
    limited = ordered[: max(top, 0)]

    return {
        "groups": limited,
        "summary": {
            "lines": total_lines,
            "matched": matched,
            "groups": len(buckets),
        },
    }


def triage_file(path: str | Path, top: int = 5) -> dict:
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")
    content = file_path.read_text(encoding="utf-8", errors="replace")
    return triage(content, top=top)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Triagem e agrupamento de logs.")
    parser.add_argument("arquivo", help="Caminho para o arquivo de log.")
    parser.add_argument(
        "--top",
        type=int,
        default=5,
        help="Número máximo de grupos retornados (padrão: 5).",
    )
    parser.add_argument(
        "--out",
        dest="out",
        default=None,
        help="Caminho opcional para salvar o relatório JSON completo.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    result = triage_file(args.arquivo, top=args.top)

    if args.out:
        out_path = Path(args.out)
        out_path.write_text(
            json.dumps(result, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    print(json.dumps(result["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
