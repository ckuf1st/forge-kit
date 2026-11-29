# media_dedup.py
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path


class _PlanDict(dict):
    def __init__(self, *args, root_path: Path | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self._root_path = root_path


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _should_ignore(name: str) -> bool:
    return name.startswith(".") or name == "node_modules"


def plan(root) -> dict:
    root_path = Path(root)
    if not root_path.exists():
        raise FileNotFoundError(f"Root directory not found: {root}")

    by_hash: dict[str, dict] = {}
    total_files = 0

    for dirpath, dirnames, filenames in os.walk(root_path):
        dirnames[:] = [d for d in dirnames if not _should_ignore(d)]
        current_dir = Path(dirpath)

        for fname in filenames:
            if _should_ignore(fname):
                continue

            file_path = current_dir / fname
            if not file_path.is_file() or file_path.is_symlink():
                continue

            total_files += 1
            file_hash = sha256_file(file_path)
            rel_path = file_path.relative_to(root_path).as_posix()

            if file_hash not in by_hash:
                by_hash[file_hash] = {
                    "size": file_path.stat().st_size,
                    "paths": [],
                }
            by_hash[file_hash]["paths"].append(rel_path)

    groups = []
    total_reclaimable = 0

    for file_hash, data in by_hash.items():
        paths = sorted(data["paths"])
        if len(paths) < 2:
            continue

        keep = paths[0]
        duplicates = paths[1:]
        size = data["size"]
        reclaimable = size * len(duplicates)
        total_reclaimable += reclaimable

        groups.append(
            {
                "hash": file_hash,
                "size": size,
                "keep": keep,
                "duplicates": duplicates,
                "reclaimable": reclaimable,
            }
        )

    groups.sort(key=lambda g: (-g["reclaimable"], g["hash"]))

    return _PlanDict(
        {
            "groups": groups,
            "summary": {
                "files": total_files,
                "duplicate_groups": len(groups),
                "reclaimable": total_reclaimable,
            },
        },
        root_path=root_path,
    )


def apply_dry(plano: dict) -> dict:
    would_delete = sorted(
        dup for group in plano.get("groups", []) for dup in group.get("duplicates", [])
    )
    return {
        "would_delete": would_delete,
        "count": len(would_delete),
    }


def apply(plano: dict, root=None) -> dict:
    if root is not None:
        root_path = Path(root)
    elif isinstance(plano, _PlanDict) and plano._root_path is not None:
        root_path = plano._root_path
    else:
        root_path = Path(".")

    deleted = []

    for group in plano.get("groups", []):
        keep = group.get("keep")
        for dup in group.get("duplicates", []):
            if dup == keep:
                continue
            target = Path(dup)
            if not target.is_absolute():
                target = root_path / target
            target.unlink()
            deleted.append(dup)

    deleted.sort()
    return {
        "deleted": deleted,
        "count": len(deleted),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Media file deduplicator")
    parser.add_argument("root", help="Diretório raiz para varredura")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Executa a exclusão dos arquivos duplicados",
    )
    parser.add_argument(
        "--out",
        metavar="ARQUIVO.json",
        help="Salva o plano completo em arquivo JSON",
    )

    args = parser.parse_args(argv)

    plano = plan(args.root)

    if args.out:
        out_path = Path(args.out)
        out_path.write_text(
            json.dumps(plano, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    if args.apply:
        res = apply(plano, root=args.root)
        print(json.dumps({"deleted": res["count"]}, ensure_ascii=False))
    else:
        print(json.dumps(plano["summary"], ensure_ascii=False))

    return 0


if __name__ == "__main__":
    sys.exit(main())
