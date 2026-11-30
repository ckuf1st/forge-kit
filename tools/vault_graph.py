# vault_graph.py
import argparse
import json
import re
from collections import deque
from pathlib import Path

_NUMBERED_PAGE_PATTERN = re.compile(r"^(pagina|page)[-_ ]?\d+$")
_INDEX_PREFIXES = ("readme", "indice", "índice", "index")


def _extract_stem(raw_path: str) -> str:
    clean_path = raw_path.split("#", 1)[0]
    filename = clean_path.rsplit("/", 1)[-1]
    if filename.lower().endswith(".md"):
        filename = filename[:-3]
    return filename.lower()


def is_index_page(path) -> bool:
    stem = _extract_stem(str(path))
    if any(stem.startswith(prefix) for prefix in _INDEX_PREFIXES):
        return True
    return bool(_NUMBERED_PAGE_PATTERN.match(stem))


def detect_index_pages(
    index: dict,
    min_links: int = 20,
    min_ratio: float = 0.25,
) -> list[str]:
    notes = index.get("notes") or []
    detected_paths: list[str] = []

    for note in notes:
        words = note.get("words")
        if not words or words <= 0:
            continue
        links = note.get("links") or []
        link_count = len(links)
        density = link_count / max(words, 1)
        if link_count >= min_links and density >= min_ratio:
            note_path = note.get("path")
            if note_path is not None:
                detected_paths.append(note_path)

    return sorted(set(detected_paths))


def build_graph(index: dict, exclude_index=False) -> dict:
    if exclude_index not in (False, True, "name", "content", "auto") or (
        isinstance(exclude_index, int) and not isinstance(exclude_index, bool)
    ):
        raise ValueError(f"Invalid exclude_index option: {exclude_index!r}")

    notes = index.get("notes")
    if not notes:
        return {"nodes": [], "edges": []}

    if exclude_index is False:
        excluded_paths: set[str] = set()
    elif exclude_index is True or exclude_index == "name":
        excluded_paths = {
            note["path"]
            for note in notes
            if "path" in note and is_index_page(note["path"])
        }
    elif exclude_index == "content":
        excluded_paths = set(detect_index_pages(index))
    else:
        excluded_by_name = {
            note["path"]
            for note in notes
            if "path" in note and is_index_page(note["path"])
        }
        excluded_by_content = set(detect_index_pages(index))
        excluded_paths = excluded_by_name | excluded_by_content

    nodes = sorted(
        {
            note["path"]
            for note in notes
            if "path" in note and note["path"] not in excluded_paths
        }
    )
    node_set = set(nodes)

    stems: dict[str, str] = {}
    for node_path in nodes:
        stem = _extract_stem(node_path)
        if stem not in stems:
            stems[stem] = node_path

    edge_pairs: set[tuple[str, str]] = set()
    for note in notes:
        source_path = note.get("path")
        if source_path not in node_set:
            continue
        for raw_link in note.get("links") or []:
            target_stem = _extract_stem(str(raw_link))
            target_path = stems.get(target_stem)
            if (
                target_path is not None
                and target_path in node_set
                and target_path != source_path
            ):
                edge_pairs.add((source_path, target_path))

    edges = [
        {"source": source, "target": target}
        for source, target in sorted(edge_pairs)
    ]
    return {"nodes": nodes, "edges": edges}


def metrics(graph: dict) -> dict:
    nodes: list[str] = sorted(graph.get("nodes") or [])
    edges: list[dict] = graph.get("edges") or []

    neighbors: dict[str, set[str]] = {node: set() for node in nodes}
    for edge in edges:
        source = edge.get("source")
        target = edge.get("target")
        if source in neighbors and target in neighbors and source != target:
            neighbors[source].add(target)
            neighbors[target].add(source)

    hubs = sorted(
        (
            {"path": node, "degree": len(adj)}
            for node, adj in neighbors.items()
            if len(adj) >= 2
        ),
        key=lambda item: (-item["degree"], item["path"]),
    )[:5]

    orphans = sorted(
        node for node, adj in neighbors.items() if len(adj) == 0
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
        key=lambda comp: (-len(comp), comp[0]),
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
    edges = (graph.get("edges") or [])[:limit]
    lines = ["graph LR"]
    for edge in edges:
        source = str(edge["source"]).replace('"', "'")
        target = str(edge["target"]).replace('"', "'")
        lines.append(f'  "{source}" --> "{target}"')
    return "\n".join(lines) + "\n"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a note graph and metrics from a vault index."
    )
    parser.add_argument("index_file", help="Path to the vault index JSON.")
    parser.add_argument(
        "--out",
        dest="out_file",
        default=None,
        help="Write graph and metrics JSON to this path.",
    )
    parser.add_argument(
        "--mermaid",
        dest="mermaid_file",
        default=None,
        help="Write Mermaid diagram to this path.",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=50,
        help="Maximum number of edges in Mermaid output (default: 50).",
    )
    parser.add_argument(
        "--exclude-index",
        nargs="?",
        const="auto",
        default=False,
        choices=["name", "content", "auto"],
        help="Exclude index pages by name, content, or auto.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    index_path = Path(args.index_file)
    if not index_path.exists():
        raise FileNotFoundError(f"Index file not found: {index_path}")

    index_payload = json.loads(index_path.read_text(encoding="utf-8"))
    graph = build_graph(index_payload, exclude_index=args.exclude_index)
    graph_metrics = metrics(graph)

    if args.out_file:
        out_path = Path(args.out_file)
        output_payload = {"graph": graph, "metrics": graph_metrics}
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

    print(json.dumps(graph_metrics["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
