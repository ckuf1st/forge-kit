# knowledge_cli.py
import argparse
import json
import sys
from pathlib import Path

_CURRENT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_CURRENT_DIR))

for _candidate_dir in (_CURRENT_DIR.parent, Path.cwd()):
    for _subpath in (_candidate_dir, _candidate_dir / "src", _candidate_dir / "tools"):
        _resolved = str(_subpath)
        if _subpath.is_dir() and _resolved not in sys.path:
            sys.path.append(_resolved)

try:
    import kcli_core
    import kcli_format
except ModuleNotFoundError:
    for _mod_name in ("kcli_core", "kcli_format"):
        for _match in _CURRENT_DIR.parent.rglob(f"{_mod_name}.py"):
            _match_parent = str(_match.parent)
            if _match_parent not in sys.path:
                sys.path.insert(0, _match_parent)
    import kcli_core
    import kcli_format


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="knowledge_cli")
    parser.add_argument(
        "--tools-dir",
        required=True,
        help="Diretorio com os scripts das ferramentas.",
    )
    parser.add_argument(
        "--path",
        default=".",
        help="Caminho de entrada (padrao: '.').",
    )
    parser.add_argument(
        "--out-dir",
        default="out",
        help="Diretorio de saida (padrao: 'out').",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="Tempo limite de execucao em segundos (padrao: 120).",
    )
    parser.add_argument(
        "--mode",
        default="summary",
        choices=("json", "text", "summary"),
        help="Modo de formatacao da saida (padrao: 'summary').",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("list", help="Lista as ferramentas disponiveis.")
    subparsers.add_parser(
        "doctor",
        help="Executa todas as ferramentas em modo de simulacao.",
    )

    for tool_name in kcli_core.tool_names():
        tool_parser = subparsers.add_parser(
            tool_name,
            help=f"Executa a ferramenta {tool_name}.",
        )
        tool_parser.add_argument(
            "--path",
            default=argparse.SUPPRESS,
            help="Caminho de entrada especifico (sobrescreve --path global).",
        )
        tool_parser.add_argument(
            "--out",
            default=None,
            help="Arquivo de saida especifico.",
        )

    return parser


def _is_execution_ok(outcome: object) -> bool:
    if isinstance(outcome, dict):
        if "ok" in outcome:
            return bool(outcome["ok"])
        if "status" in outcome:
            return outcome["status"] == "ok"
        if "returncode" in outcome:
            return outcome["returncode"] == 0
    return bool(outcome)


def _invoke_tool(
    tool_name: str,
    input_path: str,
    output_path: Path,
    tools_dir: Path,
    timeout: int,
) -> dict:
    try:
        return kcli_core.run_tool(
            tool_name,
            path=input_path,
            out=output_path,
            tools_dir=tools_dir,
            timeout=timeout,
        )
    except TypeError:
        return kcli_core.run_tool(
            tool_name,
            input_path,
            output_path,
            tools_dir,
            timeout,
        )


def execute(args: argparse.Namespace) -> dict:
    tools_dir = Path(args.tools_dir)
    if not tools_dir.is_dir():
        raise FileNotFoundError(f"Diretorio de ferramentas inexistente: {tools_dir}")

    available_tools = list(kcli_core.tool_names())

    if args.command == "list":
        payload = {"status": "ok", "tools": available_tools}
        return {
            "status": "ok",
            "tools": available_tools,
            "rendered": json.dumps(payload, ensure_ascii=False),
        }

    if args.command == "doctor":
        outcomes = []
        for tool_name in available_tools:
            output_path = Path(args.out_dir) / "doctor" / f"{tool_name}.json"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            outcome = _invoke_tool(
                tool_name=tool_name,
                input_path=args.path,
                output_path=output_path,
                tools_dir=tools_dir,
                timeout=args.timeout,
            )
            outcomes.append(outcome)

        all_succeeded = all(_is_execution_ok(item) for item in outcomes)
        return {
            "status": "ok" if all_succeeded else "failed",
            "results": outcomes,
            "rendered": kcli_format.render(outcomes, args.mode),
        }

    tool_name = args.command
    custom_out = getattr(args, "out", None)
    output_path = (
        Path(custom_out)
        if custom_out
        else Path(args.out_dir) / f"{tool_name}.json"
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    outcome = _invoke_tool(
        tool_name=tool_name,
        input_path=args.path,
        output_path=output_path,
        tools_dir=tools_dir,
        timeout=args.timeout,
    )
    succeeded = _is_execution_ok(outcome)
    return {
        "status": "ok" if succeeded else "failed",
        "results": [outcome],
        "rendered": kcli_format.render([outcome], args.mode),
    }


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    parsed_args = parser.parse_args(argv)
    execution_result = execute(parsed_args)

    rendered_output = execution_result.get("rendered", "")
    if rendered_output:
        sys.stdout.write(rendered_output)
        if not rendered_output.endswith("\n"):
            sys.stdout.write("\n")

    exit_code = 0 if execution_result.get("status") == "ok" else 1
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
