# vault_health.py
from __future__ import annotations

import argparse
import json
from collections import deque
from pathlib import Path
from typing import Any


def _normalize_target(raw_link: str) -> str:
    without_anchor = raw_link.split("#", 1)[0]
    basename = without_anchor.rsplit("/", 1)[-1]
    if basename.lower().endswith(".md"):
        basename = basename[:-3]
    return basename.strip().lower()


def _extract_flagged_count(budget: dict[str, Any] | None) -> int:
    if not isinstance(budget, dict):
        return 0
    summary = budget.get("summary")
    if not isinstance(summary, dict):
        return 0
    flagged = summary.get("flagged")
    if isinstance(flagged, int) and not isinstance(flagged, bool):
        return max(0, flagged)
    return 0


def _count_connected_components(
    nodes: list[str],
    neighbors: dict[str, set[str]],
) -> int:
    visited: set[str] = set()
    components = 0

    for node in nodes:
        if node in visited:
            continue
        components += 1
        visited.add(node)
        queue: deque[str] = deque([node])
        while queue:
            current = queue.popleft()
            for adjacent in neighbors[current]:
                if adjacent not in visited:
                    visited.add(adjacent)
                    queue.append(adjacent)

    return components


def grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def health(index: dict[str, Any], budget: dict[str, Any] | None = None) -> dict[str, Any]:
    raw_notes = index.get("notes") if isinstance(index, dict) else None
    if not isinstance(raw_notes, list) or not raw_notes:
        return {
            "score": 100,
            "grade": "A",
            "findings": {
                "notes": 0,
                "edges": 0,
                "broken_links": 0,
                "orphans": 0,
                "hubs": 0,
                "components": 0,
                "tag_coverage": 0.0,
                "flagged_files": 0,
            },
            "actions": ["Vault vazio"],
        }

    notes_by_path: dict[str, dict[str, Any]] = {}
    for note in raw_notes:
        if isinstance(note, dict) and isinstance(note.get("path"), str):
            notes_by_path[note["path"]] = note

    nodes = sorted(notes_by_path.keys())
    if not nodes:
        return {
            "score": 100,
            "grade": "A",
            "findings": {
                "notes": 0,
                "edges": 0,
                "broken_links": 0,
                "orphans": 0,
                "hubs": 0,
                "components": 0,
                "tag_coverage": 0.0,
                "flagged_files": 0,
            },
            "actions": ["Vault vazio"],
        }

    stem_to_nodes: dict[str, list[str]] = {}
    for path in nodes:
        key = _normalize_target(path)
        stem_to_nodes.setdefault(key, []).append(path)

    edges: set[tuple[str, str]] = set()
    neighbors: dict[str, set[str]] = {node: set() for node in nodes}
    broken_links = 0
    notes_with_tags = 0

    for source in nodes:
        note = notes_by_path[source]

        tags = note.get("tags")
        if isinstance(tags, (list, tuple, set)) and len(tags) > 0 or isinstance(tags, str) and tags.strip():
            notes_with_tags += 1

        note_broken = note.get("broken_links")
        if isinstance(note_broken, list):
            broken_links += len(note_broken)

        links = note.get("links")
        if not isinstance(links, list):
            continue

        for raw_link in links:
            if not isinstance(raw_link, str):
                continue
            target_key = _normalize_target(raw_link)
            if not target_key:
                continue
            matched_targets = stem_to_nodes.get(target_key)
            if not matched_targets:
                continue
            for target in matched_targets:
                if target != source:
                    edges.add((source, target))
                    neighbors[source].add(target)
                    neighbors[target].add(source)

    degrees = {node: len(neighbors[node]) for node in nodes}
    hubs = sorted(
        (node for node, degree in degrees.items() if degree >= 2),
        key=lambda node: (-degrees[node], node),
    )
    orphans = [node for node in nodes if degrees[node] == 0]
    components = _count_connected_components(nodes, neighbors)

    total_notes = len(nodes)
    tag_coverage = notes_with_tags / total_notes if total_notes > 0 else 0.0
    flagged_files = _extract_flagged_count(budget)

    broken_penalty = min(20, broken_links * 2)
    orphans_penalty = min(10, len(orphans))
    components_penalty = min(20, max(0, components - 1) * 5)
    tags_penalty = 20 if tag_coverage < 0.5 else 0
    flagged_penalty = min(10, flagged_files)

    score = max(
        0,
        100
        - broken_penalty
        - orphans_penalty
        - components_penalty
        - tags_penalty
        - flagged_penalty,
    )

    candidate_actions: list[tuple[int, int, str]] = []
    if broken_links > 0:
        candidate_actions.append(
            (broken_penalty, 0, f"Corrigir {broken_links} links quebrados")
        )
    if len(orphans) > 0:
        candidate_actions.append(
            (orphans_penalty, 1, f"Conectar {len(orphans)} notas orfas")
        )
    if components > 1:
        candidate_actions.append(
            (components_penalty, 2, f"Reduzir fragmentacao: {components} componentes")
        )
    if tag_coverage < 0.5:
        coverage_pct = round(tag_coverage * 100)
        candidate_actions.append(
            (tags_penalty, 3, f"Melhorar cobertura de tags ({coverage_pct}%)")
        )
    if flagged_files > 0:
        candidate_actions.append(
            (flagged_penalty, 4, f"Dividir {flagged_files} arquivos grandes")
        )

    # Ordem explicita da spec: broken, orphans, components, tags, flagged.
    actions = [label for _, _, label in candidate_actions] or ["Vault saudavel"]

    return {
        "score": score,
        "grade": grade(score),
        "findings": {
            "notes": total_notes,
            "edges": len(edges),
            "broken_links": broken_links,
            "orphans": len(orphans),
            "hubs": len(hubs),
            "components": components,
            "tag_coverage": tag_coverage,
            "flagged_files": flagged_files,
        },
        "actions": actions,
    }


def _load_budget(budget_path: str | None) -> dict[str, Any] | None:
    if not budget_path:
        return None
    try:
        content = Path(budget_path).read_text(encoding="utf-8")
        parsed = json.loads(content)
    except (OSError, json.JSONDecodeError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Avalia a saude do grafo de notas.")
    parser.add_argument("index_file", help="Caminho para o arquivo JSON do indice.")
    parser.add_argument(
        "--budget",
        dest="budget_file",
        default=None,
        help="Caminho opcional para o JSON do context_budget.",
    )
    parser.add_argument(
        "--out",
        dest="out_file",
        default=None,
        help="Caminho opcional para salvar o relatorio completo em JSON.",
    )
    args = parser.parse_args(argv)

    index_path = Path(args.index_file)
    if not index_path.exists():
        raise FileNotFoundError(f"Arquivo de indice nao encontrado: {index_path}")

    index_payload = json.loads(index_path.read_text(encoding="utf-8"))
    budget_payload = _load_budget(args.budget_file)
    report = health(index_payload, budget_payload)

    if args.out_file:
        out_path = Path(args.out_file)
        out_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    summary = {
        "score": report["score"],
        "grade": report["grade"],
        "actions": len(report["actions"]),
    }
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
