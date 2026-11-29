# corpus_query.py
import argparse
import json
from pathlib import Path


def chunk_lines(text: str, size: int = 200, overlap: int = 20) -> list[dict]:
    lines = text.splitlines()
    if not lines:
        return []
    if overlap >= size:
        overlap = size - 1
    step = size - overlap

    chunks = []
    start = 0
    i = 0
    total_lines = len(lines)

    while start < total_lines:
        end = min(start + size, total_lines)
        chunk_text = "\n".join(lines[start:end])
        chunks.append(
            {
                "index": i,
                "start_line": start + 1,
                "end_line": end,
                "text": chunk_text,
                "tokens": (len(chunk_text) + 3) // 4,
            }
        )
        start += step
        i += 1

    return chunks


def build_index(paths, size: int = 200, overlap: int = 20) -> dict:
    all_chunks = []
    total_tokens = 0
    path_list = list(paths)

    for p in path_list:
        path_obj = Path(p)
        if not path_obj.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {p}")
        content = path_obj.read_text(encoding="utf-8", errors="replace")
        file_chunks = chunk_lines(content, size=size, overlap=overlap)
        path_str = str(p)
        for chunk in file_chunks:
            chunk["path"] = path_str
            total_tokens += chunk["tokens"]
            all_chunks.append(chunk)

    return {
        "chunks": all_chunks,
        "summary": {
            "files": len(path_list),
            "chunks": len(all_chunks),
            "tokens": total_tokens,
        },
    }


def query(index: dict, terms: str, top: int = 3, budget: int = 1200) -> dict:
    words = terms.split()
    if not words:
        return {
            "results": [],
            "summary": {"matches": 0, "returned": 0, "tokens": 0},
        }

    distinct_words = {w.lower() for w in words}
    scored = []

    for chunk in index.get("chunks", []):
        text_lower = chunk["text"].lower()
        score = sum(1 for w in distinct_words if w in text_lower)
        if score > 0:
            scored.append((score, chunk))

    total_matches = len(scored)
    scored.sort(key=lambda item: (-item[0], item[1]["path"], item[1]["index"]))
    candidates = scored[:top]

    results = []
    used_tokens = 0

    for idx, (score, chunk) in enumerate(candidates):
        chunk_tokens = chunk["tokens"]
        if idx == 0 or used_tokens + chunk_tokens <= budget:
            results.append(
                {
                    "path": chunk["path"],
                    "start_line": chunk["start_line"],
                    "end_line": chunk["end_line"],
                    "score": score,
                    "tokens": chunk_tokens,
                    "text": chunk["text"],
                }
            )
            used_tokens += chunk_tokens
        else:
            break

    return {
        "results": results,
        "summary": {
            "matches": total_matches,
            "returned": len(results),
            "tokens": used_tokens,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Ferramenta de recuperação local.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_parser = subparsers.add_parser("build")
    build_parser.add_argument("files", nargs="+")
    build_parser.add_argument("--out", required=True)
    build_parser.add_argument("--size", type=int, default=40,
                              help="linhas por trecho (padrao 40, ~1k tokens)")
    build_parser.add_argument("--overlap", type=int, default=5,
                              help="linhas repetidas entre trechos")

    query_parser = subparsers.add_parser("query")
    query_parser.add_argument("index")
    query_parser.add_argument("terms")
    query_parser.add_argument("--top", type=int, default=3)
    query_parser.add_argument("--budget", type=int, default=1200)

    args = parser.parse_args()

    if args.command == "build":
        index_data = build_index(args.files, size=args.size, overlap=args.overlap)
        out_path = Path(args.out)
        out_path.write_text(
            json.dumps(index_data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(json.dumps(index_data["summary"], ensure_ascii=False))

    elif args.command == "query":
        index_path = Path(args.index)
        if not index_path.is_file():
            raise FileNotFoundError(f"Arquivo de índice não encontrado: {args.index}")
        index_data = json.loads(index_path.read_text(encoding="utf-8"))
        res = query(index_data, args.terms, top=args.top, budget=args.budget)
        print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
