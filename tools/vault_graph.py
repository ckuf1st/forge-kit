# vault_graph.py
import argparse
import json
import re
from collections import deque
from pathlib import Path

_NUMBERED_PAGE_RE = re.compile(r"^(pagina|page)[-_ ]?\d+$")
_INDEX_PREFIXES = ("indice", "índice", "index")


def _stem_key(raw_target: str) -> str:
    without_anchor = raw_target.split("#", 1)[0]
    last_segment = without_anchor.rsplit("/", 1)[-1]
    if last_segment.lower().endswith(".md"):
        last_segment = last_segment[:-3]
    return last_segment.lower()


def is_index_page(path) -> bool:
    stem = Path(path).stem.lower()
    if stem.startswith("readme"):
        return True
    if any(stem.startswith(prefix) for prefix in _INDEX_PREFIXES):
        return True
    return bool(_NUMBERED_PAGE_RE.match(stem))


def detect_index_pages(
    index: dict,
    min_links: int = 20,
    min_ratio: float = 0.25,
    dense_min: int = 200,
) -> list[str]:
    notes = index.get("notes", [])
    detected: set[str] = set()
    for note in notes:
        note_path = note.get("path")
        if not note_path:
            continue
        links = note.get("links") or []
        link_count = len(links)
        words = note.get("words") or 0

        is_short_index = (
            words > 0
            and link_count >= min_links
            and (link_count / max(words, 1)) >= min_ratio
        )
        is_long_index = link_count >= dense_min

        if is_short_index or is_long_index:
            detected.add(note_path)

    return sorted(detected)


def build_graph(index: dict, exclude_index=False) -> dict:
    if exclude_index not in (False, True, "name", "content", "auto"):
        raise ValueError(f"Valor desconhecido para exclude_index: {exclude_index!r}")

    notes = index.get("notes")
    if not notes:
        return {"nodes": [], "edges": []}

    if exclude_index is False:
        excluded_paths: set[str] = set()
    elif exclude_index is True or exclude_index == "name":
        excluded_paths = {
            note["path"]
            for note in notes
            if note.get("path") and is_index_page(note["path"])
        }
    elif exclude_index == "content":
        excluded_paths = set(detect_index_pages(index))
    else:
        name_excluded = {
            note["path"]
            for note in notes
            if note.get("path") and is_index_page(note["path"])
        }
        content_excluded = set(detect_index_pages(index))
        excluded_paths = name_excluded | content_excluded

    all_paths = sorted(
        {
            note["path"]
            for note in notes
            if note.get("path") and note["path"] not in excluded_paths
        }
    )
    valid_nodes = set(all_paths)

    stems: dict[str, str] = {}
    for note_path in all_paths:
        stem = _stem_key(note_path)
        if stem not in stems:
            stems[stem] = note_path

    edge_pairs: set[tuple[str, str]] = set()
    for note in notes:
        source_path = note.get("path")
        if not source_path or source_path not in valid_nodes:
            continue
        for raw_link in note.get("links") or []:
            if not raw_link:
                continue
            target_stem = _stem_key(raw_link)
            target_path = stems.get(target_stem)
            if target_path and target_path in valid_nodes and target_path != source_path:
                edge_pairs.add((source_path, target_path))

    edges = [
        {"source": source, "target": target}
        for source, target in sorted(edge_pairs)
    ]
    return {"nodes": all_paths, "edges": edges}


def metrics(graph: dict) -> dict:
    nodes: list[str] = graph.get("nodes", [])
    edges: list[dict] = graph.get("edges", [])

    neighbors: dict[str, set[str]] = {node: set() for node in nodes}
    for edge in edges:
        source = edge["source"]
        target = edge["target"]
        if source in neighbors and target in neighbors and source != target:
            neighbors[source].add(target)
            neighbors[target].add(source)

    degrees = {node: len(adj) for node, adj in neighbors.items()}

    hub_candidates = [
        (node, deg) for node, deg in degrees.items() if deg >= 2
    ]
    hub_candidates.sort(key=lambda item: (-item[1], item[0]))
    hubs = [
        {"path": node, "degree": deg} for node, deg in hub_candidates[:5]
    ]

    orphans = sorted(node for node, deg in degrees.items() if deg == 0)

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
            for neighbor in neighbors[current]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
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
    edges = graph.get("edges", [])
    lines = ["graph LR"]
    for edge in edges[:limit]:
        source = edge["source"].replace('"', "'")
        target = edge["target"].replace('"', "'")
        lines.append(f'  "{source}" --> "{target}"')
    return "\n".join(lines) + "\n"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Constrói grafo de notas e calcula métricas a partir do índice."
    )
    parser.add_argument("index_file", help="Caminho para o arquivo JSON do índice.")
    parser.add_argument("--out", dest="out_file", help="Arquivo JSON de saída.")
    parser.add_argument(
        "--mermaid", dest="mermaid_file", help="Arquivo Mermaid (.mmd) de saída."
    )
    parser.add_argument(
        "--top",
        type=int,
        default=50,
        help="Limite de arestas no Mermaid (padrão: 50).",
    )
    parser.add_argument(
        "--exclude-index",
        nargs="?",
        const="auto",
        default=False,
        choices=["name", "content", "auto"],
        help="Exclui páginas de índice (name, content ou auto).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    index_path = Path(args.index_file)
    if not index_path.exists():
        raise FileNotFoundError(f"Arquivo de índice não encontrado: {index_path}")

    with index_path.open("r", encoding="utf-8") as handle:
        index_payload = json.load(handle)

    graph = build_graph(index_payload, exclude_index=args.exclude_index)
    graph_metrics = metrics(graph)

    if args.out_file:
        out_path = Path(args.out_file)
        output_payload = {"graph": graph, "metrics": graph_metrics}
        with out_path.open("w", encoding="utf-8") as out_handle:
            json.dump(output_payload, out_handle, indent=2, ensure_ascii=False)

    if args.mermaid_file:
        mermaid_path = Path(args.mermaid_file)
        mermaid_text = mermaid(graph, limit=args.top)
        with mermaid_path.open("w", encoding="utf-8") as mmd_handle:
            mmd_handle.write(mermaid_text)

    print(json.dumps(graph_metrics["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
