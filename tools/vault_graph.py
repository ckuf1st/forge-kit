# vault_graph.py
import argparse
import json
import re
from collections import deque
from pathlib import Path

INDEX_PREFIXES = ("readme", "indice", "índice", "index")
NUMBERED_PAGE_PATTERN = re.compile(r"^(pagina|page)[-_ ]?\d+$")


def is_index_page(path: str | Path) -> bool:
    stem = Path(path).stem.lower()
    if any(stem.startswith(prefix) for prefix in INDEX_PREFIXES):
        return True
    return bool(NUMBERED_PAGE_PATTERN.match(stem))


def _normalize_link_target(target: str) -> str:
    without_anchor = target.split("#", 1)[0]
    filename = without_anchor.rsplit("/", 1)[-1]
    if filename.lower().endswith(".md"):
        filename = filename[:-3]
    return filename.lower()


def build_graph(index: dict, exclude_index: bool = False) -> dict:
    notes = index.get("notes")
    if not notes:
        return {"nodes": [], "edges": []}

    raw_paths = {note["path"] for note in notes if "path" in note}
    if exclude_index:
        nodes = sorted(path for path in raw_paths if not is_index_page(path))
    else:
        nodes = sorted(raw_paths)

    node_set = set(nodes)
    stems: dict[str, str] = {}
    for node_path in nodes:
        stem = Path(node_path).stem.lower()
        if stem not in stems:
            stems[stem] = node_path

    edge_pairs: set[tuple[str, str]] = set()
    for note in notes:
        source_path = note.get("path")
        if source_path not in node_set:
            continue
        for raw_link in note.get("links", []):
            normalized_stem = _normalize_link_target(raw_link)
            target_path = stems.get(normalized_stem)
            if target_path and target_path != source_path:
                edge_pairs.add((source_path, target_path))

    edges = [
        {"source": source, "target": target}
        for source, target in sorted(edge_pairs)
    ]
    return {"nodes": nodes, "edges": edges}


def metrics(graph: dict) -> dict:
    nodes: list[str] = graph.get("nodes", [])
    edges: list[dict[str, str]] = graph.get("edges", [])

    neighbors: dict[str, set[str]] = {node: set() for node in nodes}
    for edge in edges:
        source = edge["source"]
        target = edge["target"]
        if source in neighbors and target in neighbors:
            neighbors[source].add(target)
            neighbors[target].add(source)

    hub_candidates = [
        {"path": node, "degree": len(adjacent)}
        for node, adjacent in neighbors.items()
        if len(adjacent) >= 2
    ]
    hub_candidates.sort(key=lambda item: (-item["degree"], item["path"]))
    hubs = hub_candidates[:5]

    orphans = sorted(
        node for node, adjacent in neighbors.items() if len(adjacent) == 0
    )

    visited: set[str] = set()
    raw_components: list[list[str]] = []
    for node in nodes:
        if node in visited:
            continue
        component: list[str] = []
        queue: deque[str] = deque([node])
        visited.add(node)
        while queue:
            current = queue.popleft()
            component.append(current)
            for neighbor in neighbors[current]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        raw_components.append(sorted(component))

    components = sorted(
        raw_components,
        key=lambda component_nodes: (-len(component_nodes), component_nodes[0]),
    )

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
    edges = graph.get("edges", [])
    if not edges or limit <= 0:
        return "graph LR\n"

    lines = ["graph LR"]
    for edge in edges[:limit]:
        safe_source = edge["source"].replace('"', "'")
        safe_target = edge["target"].replace('"', "'")
        lines.append(f'  "{safe_source}" --> "{safe_target}"')
    return "\n".join(lines) + "\n"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze vault link graph.")
    parser.add_argument("index_file", help="Path to the vault index JSON file.")
    parser.add_argument(
        "--out",
        dest="out_file",
        default=None,
        help="Output JSON file path for graph and metrics.",
    )
    parser.add_argument(
        "--mermaid",
        dest="mermaid_file",
        default=None,
        help="Output Mermaid diagram file path.",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=50,
        help="Maximum number of edges in Mermaid output (default: 50).",
    )
    parser.add_argument(
        "--exclude-index",
        action="store_true",
        help="Exclude index/README/numbered pages from the graph.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    index_path = Path(args.index_file)
    with index_path.open("r", encoding="utf-8") as handle:
        index_payload = json.load(handle)

    graph = build_graph(index_payload, exclude_index=args.exclude_index)
    computed_metrics = metrics(graph)

    if args.out_file:
        out_path = Path(args.out_file)
        output_payload = {"graph": graph, "metrics": computed_metrics}
        out_path.write_text(
            json.dumps(output_payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    if args.mermaid_file:
        mermaid_path = Path(args.mermaid_file)
        mermaid_path.write_text(
            mermaid(graph, limit=args.top),
            encoding="utf-8",
        )

    print(json.dumps(computed_metrics["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
