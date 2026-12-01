# spec_factory.py
import argparse
import importlib.util
import json
import re
import sys
import unicodedata
from pathlib import Path


def normalize_task(description: str) -> str:
    if not isinstance(description, str):
        raise TypeError("Task description must be a string.")
    normalized = " ".join(description.split())
    if not normalized:
        raise ValueError("Task description cannot be empty.")
    return normalized


def _derive_slug(normalized_description: str) -> str:
    ascii_text = (
        unicodedata.normalize("NFKD", normalized_description)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    cleaned = re.sub(r"[^a-z0-9]+", "_", ascii_text).strip("_")
    slug = cleaned[:30].rstrip("_")
    return slug or "program"


def _sanitize_name(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", name.strip()).strip("_")
    return cleaned or "program"


def build_spec(description: str, name: str = "program") -> str:
    task = normalize_task(description)
    module_name = _sanitize_name(name)
    return (
        "# spec.md\n\n"
        "## Objetivo\n"
        f"{task}\n\n"
        "## Arquivo e Execução\n"
        f"- Arquivo principal: `{module_name}.py`\n"
        f"- Comando de execução: `python {module_name}.py`\n\n"
        "## Estrutura de Retorno\n"
        "```json\n"
        "{\n"
        '  "status": "ok",\n'
        '  "result": {}\n'
        "}\n"
        "```\n\n"
        "## Tratamento de Erros\n"
        "- Levantar `ValueError` quando os parâmetros de entrada forem inválidos ou vazios.\n"
        "- Levantar `FileNotFoundError` quando o arquivo de entrada especificado não existir.\n\n"
        "## Restrições Técnicas\n"
        "- Utilizar exclusivamente a biblioteca padrão do Python, sem dependências externas.\n"
    )


def build_tests(description: str, name: str = "program") -> str:
    task = normalize_task(description)
    module_name = _sanitize_name(name)
    return (
        f'"""Testes automatizados para {module_name}: {task}."""\n\n'
        "import pytest\n\n"
        f"from {module_name} import main\n\n\n"
        "def test_main_callable() -> None:\n"
        "    assert callable(main)\n\n\n"
        "def test_invalid_input_raises_value_error() -> None:\n"
        "    with pytest.raises(ValueError):\n"
        '        main("")\n'
    )


def _extract_check_result(raw_result: object) -> tuple[int | None, list[str]]:
    if isinstance(raw_result, dict):
        raw_score = raw_result.get("score")
        score = int(raw_score) if isinstance(raw_score, (int, float)) else None
        raw_issues = raw_result.get("issues", [])
        issues = [str(item) for item in raw_issues] if isinstance(raw_issues, list) else []
        return score, issues

    if isinstance(raw_result, tuple) and len(raw_result) == 2:
        raw_score, raw_issues = raw_result
        score = int(raw_score) if isinstance(raw_score, (int, float)) else None
        issues = [str(item) for item in raw_issues] if isinstance(raw_issues, list) else []
        return score, issues

    if isinstance(raw_result, (int, float)):
        return int(raw_result), []

    score_attr = getattr(raw_result, "score", None)
    issues_attr = getattr(raw_result, "issues", [])
    score = int(score_attr) if isinstance(score_attr, (int, float)) else None
    issues = [str(item) for item in issues_attr] if isinstance(issues_attr, list) else []
    return score, issues


def create_project(
    description: str,
    out_dir: str | Path,
    name: str | None = None,
    spec_checker=None,
) -> dict[str, object]:
    normalized_description = normalize_task(description)
    project_name = (
        _derive_slug(normalized_description)
        if name is None
        else _sanitize_name(name)
    )

    output_directory = Path(out_dir)
    output_directory.mkdir(parents=True, exist_ok=True)

    spec_content = build_spec(normalized_description, name=project_name)
    test_content = build_tests(normalized_description, name=project_name)

    spec_path = output_directory / "spec.md"
    test_path = output_directory / f"test_{project_name}.py"

    spec_path.write_text(spec_content, encoding="utf-8")
    test_path.write_text(test_content, encoding="utf-8")

    score: int | None = None
    issues: list[str] = []
    if callable(spec_checker):
        checker_output = spec_checker(spec_content)
        score, issues = _extract_check_result(checker_output)

    ready = score is None or score >= 5

    return {
        "spec_path": str(spec_path),
        "test_path": str(test_path),
        "score": score,
        "ready": ready,
        "issues": issues,
    }


def _load_spec_checker(checker_path: str | Path):
    script_path = Path(checker_path)
    if not script_path.is_file():
        raise FileNotFoundError(f"Spec checker file not found: {script_path}")

    module_spec = importlib.util.spec_from_file_location(
        "external_spec_checker", script_path
    )
    if module_spec is None or module_spec.loader is None:
        raise ImportError(f"Could not load spec checker from: {script_path}")

    checker_module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(checker_module)

    check_func = getattr(checker_module, "check", None)
    if not callable(check_func):
        raise TypeError(f"Callable 'check(text)' not found in: {script_path}")

    return check_func


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Gera spec.md e esqueleto de testes pytest a partir de uma descrição."
    )
    parser.add_argument("description", help="Descrição da tarefa.")
    parser.add_argument("--name", default=None, help="Nome base do módulo.")
    parser.add_argument(
        "--out-dir",
        default="out",
        help="Diretório de saída dos arquivos gerados (padrão: out).",
    )
    parser.add_argument(
        "--spec-check",
        default=None,
        help="Caminho para arquivo Python contendo check(text).",
    )

    parsed_args = parser.parse_args(argv)

    checker_callable = (
        _load_spec_checker(parsed_args.spec_check)
        if parsed_args.spec_check is not None
        else None
    )

    outcome = create_project(
        description=parsed_args.description,
        out_dir=parsed_args.out_dir,
        name=parsed_args.name,
        spec_checker=checker_callable,
    )

    sys.stdout.write(json.dumps(outcome, ensure_ascii=False) + "\n")
    return 0 if outcome["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
