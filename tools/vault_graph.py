# vault_graph.py
import argparse
import json
import sys
from collections import deque
from pathlib import Path


def _normalize_stem(raw_target: str) -> str:
    without_anchor = raw_target.split("#", 1)[0].strip()
    basename = without_anchor.rsplit("/", 1)[-1]
    if basename.lower().endswith(".md"):
        basename = basename[:-3]
    return basename.lower()


def build_graph(index: dict) -> dict:
    notes = index.get("notes")
    if not notes:
        return {"nodes": [], "edges": []}

    unique_paths = sorted(
        {note["path"] for note in notes if isinstance(note, dict) and "path" in note}
    )

    stems: dict[str, str] = {}
    for note_path in unique_paths:
        stem = _normalize_stem(note_path)
        if stem and stem not in stems:
            stems[stem] = note_path

    edge_pairs: set[tuple[str, str]] = set()
    for note in notes:
        if not isinstance(note, dict) or "path" not in note:
            continue
        source_path = note["path"]
        raw_links = note.get("links") or []
        for raw_link in raw_links:
            if not isinstance(raw_link, str):
                continue
            target_stem = _normalize_stem(raw_link)
            target_path = stems.get(target_stem)
            if target_path and target_path != source_path:
                edge_pairs.add((source_path, target_path))

    sorted_edges = [
        {"source": source, "target": target}
        for source, target in sorted(edge_pairs)
    ]
    return {"nodes": unique_paths, "edges": sorted_edges}


def metrics(graph: dict) -> dict:
    nodes: list[str] = list(graph.get("nodes") or [])
    edges: list[dict] = list(graph.get("edges") or [])

    neighbors: dict[str, set[str]] = {node: set() for node in nodes}
    for edge in edges:
        source = edge.get("source")
        target = edge.get("target")
        if source in neighbors and target in neighbors and source != target:
            neighbors[source].add(target)
            neighbors[target].add(source)

    degrees = {node: len(adj) for node, adj in neighbors.items()}

    hub_candidates = [
        (node, degree) for node, degree in degrees.items() if degree >= 2
    ]
    hub_candidates.sort(key=lambda item: (-item[1], item[0]))
    hubs = [
        {"path": node, "degree": degree}
        for node, degree in hub_candidates[:5]
    ]

    orphans = sorted(node for node, degree in degrees.items() if degree == 0)

    visited: set[str] = set()
    components: list[list[str]] = []
    for node in sorted(nodes):
        if node in visited:
            continue
        component: list[str] = []
        queue: deque[str] = deque([node])
        visited.add(node)
        while queue:
            current = queue.popleft()
            component.append(current)
            for adjacent in neighbors[current]:
                if adjacent not in visited:
                    visited.add(adjacent)
                    queue.append(adjacent)
        component.sort()
        components.append(component)

    components.sort(key=lambda comp: (-len(comp), comp[0]))

    summary = {
        "nodes": len(nodes),
        "edges": len(edges),
        "hubs": len(hubs),
        "orphans": len(orphans),
        "components": len(components),
    }
    return {
        "hubs": hubs,
        "orphans": orphans,
        "components": components,
        "summary": summary,
    }


def mermaid(graph: dict, limit: int = 50) -> str:
    edges: list[dict] = list(graph.get("edges") or [])
    lines = ["graph LR"]
    for edge in edges[: max(0, limit)]:
        source = str(edge["source"]).replace('"', "'")
        target = str(edge["target"]).replace('"', "'")
        lines.append(f'  "{source}" --> "{target}"')
    return "\n".join(lines) + "\n"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Gera grafo e métricas a partir de um índice de vault."
    )
    parser.add_argument("index_file", help="Caminho para o arquivo INDICE.json")
    parser.add_argument(
        "--out",
        dest="out_file",
        default=None,
        help="Arquivo JSON de saída com grafo e métricas",
    )
    parser.add_argument(
        "--mermaid",
        dest="mermaid_file",
        default=None,
        help="Arquivo .mmd de saída com diagrama Mermaid",
    )
    parser.add_argument(
        "--top",
        dest="top",
        type=int,
        default=50,
        help="Limite máximo de arestas no diagrama Mermaid (padrão: 50)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    index_path = Path(args.index_file)
    if not index_path.is_file():
        raise FileNotFoundError(f"Arquivo de índice não encontrado: {index_path}")

    raw_content = index_path.read_text(encoding="utf-8")
    index_payload = json.loads(raw_content)

    graph_payload = build_graph(index_payload)
    metrics_payload = metrics(graph_payload)

    if args.out_file:
        out_path = Path(args.out_file)
        combined = {"graph": graph_payload, "metrics": metrics_payload}
        out_path.write_text(
            json.dumps(combined, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    if args.mermaid_file:
        mermaid_path = Path(args.mermaid_file)
        mermaid_path.write_text(
            mermaid(graph_payload, limit=args.top),
            encoding="utf-8",
        )

    sys.stdout.write(
        json.dumps(metrics_payload["summary"], ensure_ascii=False) + "\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
