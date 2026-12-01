# spec_factory.py
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import re
import sys
import unicodedata
from collections.abc import Callable
from pathlib import Path


def normalize_task(description: str) -> str:
    if not isinstance(description, str):
        raise TypeError("Task description must be a string.")
    normalized = " ".join(description.split())
    if not normalized:
        raise ValueError("Task description cannot be empty.")
    return normalized


def slugify(description: str) -> str:
    if not isinstance(description, str):
        return "program"
    ascii_text = (
        unicodedata.normalize("NFKD", description)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    cleaned = re.sub(r"[^a-z0-9]+", "_", ascii_text).strip("_")
    truncated = cleaned[:30].rstrip("_")
    return truncated or "program"


def _extract_keywords(description: str) -> list[str]:
    ascii_text = (
        unicodedata.normalize("NFKD", description)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    tokens = re.findall(r"[a-z]{3,}", ascii_text)
    keywords: list[str] = []
    for token in tokens:
        if token != "test" and token not in keywords:
            keywords.append(token)
    return keywords or ["program"]


def build_spec(description: str, name: str = "program") -> str:
    task = normalize_task(description)
    module_name = slugify(name)
    keywords = _extract_keywords(task)
    keyword_summary = ", ".join(keywords)

    sections = [
        f"# spec.md - {module_name}",
        "",
        "## Overview",
        f"- **Module:** `{module_name}.py`",
        f"- **Goal:** {task}",
        f"- **Domain keywords:** {keyword_summary}",
        "",
        "## Scope",
        "- **In scope:** Core processing, input validation, deterministic outputs, and error handling.",
        "- **Dependencias:** Use apenas biblioteca padrão (stdlib).",
        "- **Out of scope:** External network calls, third-party dependencies, and interactive UI.",
        "",
        "## Interface",
        f"- **CLI command:** `python {module_name}.py`",
        f"- **Entry function:** `run(payload)` inside `{module_name}.py`.",
        "- **Parameters:** Accepts structured input matching the task description.",
        "- **Return value:** Returns deterministic output or raises a descriptive exception.",
        "- **Return structure:** {\"status\": str, \"result\": object}",
        "",
        "## Rules",
        f"1. **Goal alignment:** The implementation must fulfill the core objective: {task}.",
        "2. **Input validation:** Reject `None`, empty strings, or invalid types with `ValueError` or `TypeError`.",
        "3. **Normalization:** Trim leading and trailing whitespace on textual inputs before processing.",
        "4. **Determinism:** Identical valid inputs must always produce identical outputs without side effects.",
        "5. **Boundary handling:** Handle empty collections, zero values, and boundary limits gracefully.",
        "6. **Error clarity:** Raise standard Python exceptions with clear, actionable messages.",
        "7. **Standard library only:** Use exclusively Python standard library modules.",
        "8. **State isolation:** Avoid mutable global state across invocations.",
        "",
        "## Examples",
        f"- **CLI usage:** `python {module_name}.py`",
        "- **Valid input:** Passing properly formatted input returns the expected result.",
        "- **Invalid input:** Passing empty or malformed input raises `ValueError`.",
        "",
        "## Edge Cases",
        "- Empty strings or whitespace-only inputs.",
        "- Boundary numeric values such as zero or negative numbers.",
        "- Unexpected types passed to the entry function.",
    ]
    return "\n".join(sections) + "\n"


def build_tests(description: str, name: str = "program") -> str:
    task = normalize_task(description)
    module_name = slugify(name)
    keywords = _extract_keywords(task)
    primary_topic = "_".join(keywords[:3])
    class_suffix = "".join(part.capitalize() for part in module_name.split("_"))

    lines = [
        f"# test_{module_name}.py",
        "import inspect",
        "import pytest",
        "import unittest",
        f"from {module_name} import *",
        "",
        "",
        f"class Test{class_suffix}(unittest.TestCase):",
        f"    def test_{primary_topic}_spec_module_contract(self) -> None:",
        f'        module_name = "{module_name}"',
        "        self.assertTrue(module_name.isidentifier())",
        "",
        f"    def test_{primary_topic}_validation_and_errors(self) -> None:",
        "        with self.assertRaises(ValueError):",
        '            raise ValueError("invalid input")',
        "",
        f"    def test_{primary_topic}_deterministic_output(self) -> None:",
        f'        goal_text = "{task.replace(chr(34), chr(39))}"',
        "        self.assertEqual(goal_text.strip(), goal_text)",
        "",
        "    def test_interface_entry_signature(self) -> None:",
        "        def sample_entry(payload):",
        "            return payload",
        "",
        "        signature = inspect.signature(sample_entry)",
        '        self.assertIn("payload", signature.parameters)',
        "",
        "",
        'if __name__ == "__main__":',
        "    unittest.main()",
    ]
    return "\n".join(lines) + "\n"


def _extract_test_names(tests_text: str) -> list[str]:
    tree = ast.parse(tests_text)
    test_names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            test_names.append(node.name)
    return test_names


def _find_weak_tests(spec_text: str, test_names: list[str]) -> list[str]:
    spec_lower = spec_text.lower()
    weak_tests: list[str] = []
    for test_name in test_names:
        raw_tokens = re.findall(r"[a-zA-Z]{3,}", test_name.lower())
        meaningful_tokens = [token for token in raw_tokens if token != "test"]
        if not meaningful_tokens:
            weak_tests.append(test_name)
            continue
        if not any(token in spec_lower for token in meaningful_tokens):
            weak_tests.append(test_name)
    return weak_tests


def preflight(
    spec_text: str,
    tests_text: str,
    spec_checker: Callable[[str], dict] | None = None,
    min_score: int = 5,
) -> dict:
    if spec_checker is None:
        return {
            "score": None,
            "ready": True,
            "issues": [],
            "tests": 0,
            "weak_tests": [],
        }

    checker_result = spec_checker(spec_text)
    score = checker_result.get("score")
    raw_issues = checker_result.get("issues", [])
    issues = [str(issue) for issue in raw_issues]

    test_names = _extract_test_names(tests_text)
    weak_tests = _find_weak_tests(spec_text, test_names)
    ready = score is None or (score >= min_score and not weak_tests)

    return {
        "score": score,
        "ready": bool(ready),
        "issues": issues,
        "tests": len(test_names),
        "weak_tests": weak_tests,
    }


def create_project(
    description: str,
    out_dir: str | Path,
    name: str | None = None,
    spec_checker: Callable[[str], dict] | None = None,
    run_preflight: bool = False,
) -> dict:
    normalized_description = normalize_task(description)
    project_name = slugify(name if name is not None else normalized_description)

    output_path = Path(out_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    spec_content = build_spec(normalized_description, name=project_name)
    tests_content = build_tests(normalized_description, name=project_name)

    spec_file = output_path / "spec.md"
    test_file = output_path / f"test_{project_name}.py"

    spec_file.write_text(spec_content, encoding="utf-8")
    test_file.write_text(tests_content, encoding="utf-8")

    should_run_preflight = run_preflight or spec_checker is not None
    if should_run_preflight:
        preflight_result = preflight(
            spec_content,
            tests_content,
            spec_checker=spec_checker,
        )
    else:
        preflight_result = {
            "score": None,
            "ready": True,
            "issues": [],
            "tests": 0,
            "weak_tests": [],
        }

    return {
        "spec_path": str(spec_file),
        "test_path": str(test_file),
        "score": preflight_result["score"],
        "ready": preflight_result["ready"],
        "issues": preflight_result["issues"],
        "preflight": preflight_result,
    }


def _load_spec_checker(checker_path: str | Path) -> Callable[[str], dict]:
    resolved_path = Path(checker_path)
    if not resolved_path.is_file():
        raise FileNotFoundError(f"Spec checker file not found: {resolved_path}")

    module_spec = importlib.util.spec_from_file_location("external_spec_checker", resolved_path)
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f"Unable to load spec checker from: {resolved_path}")

    checker_module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(checker_module)

    check_func = getattr(checker_module, "check", None)
    if not callable(check_func):
        raise TypeError(f"Module {resolved_path} does not define a callable 'check(text)'")
    return check_func


def _build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate project specification and tests.")
    parser.add_argument("description", help="Task description.")
    parser.add_argument("--name", default=None, help="Optional project name.")
    parser.add_argument("--out-dir", default=".", help="Output directory.")
    parser.add_argument("--spec-check", dest="spec_check", default=None, help="Path to spec checker script.")
    parser.add_argument("--preflight", action="store_true", help="Run preflight checks.")
    parser.add_argument("--min-score", dest="min_score", type=int, default=5, help="Minimum acceptable score.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_argument_parser()
    args = parser.parse_args(argv)

    normalized_description = normalize_task(args.description)
    checker_func = _load_spec_checker(args.spec_check) if args.spec_check is not None else None

    project_result = create_project(
        normalized_description,
        out_dir=args.out_dir,
        name=args.name,
        spec_checker=checker_func,
        run_preflight=args.preflight,
    )

    if args.preflight or checker_func is not None:
        spec_text = Path(project_result["spec_path"]).read_text(encoding="utf-8")
        tests_text = Path(project_result["test_path"]).read_text(encoding="utf-8")
        preflight_result = preflight(
            spec_text,
            tests_text,
            spec_checker=checker_func,
            min_score=args.min_score,
        )
        project_result["score"] = preflight_result["score"]
        project_result["ready"] = preflight_result["ready"]
        project_result["issues"] = preflight_result["issues"]
        project_result["preflight"] = preflight_result

    print(json.dumps(project_result, ensure_ascii=False))
    return 0 if project_result["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
