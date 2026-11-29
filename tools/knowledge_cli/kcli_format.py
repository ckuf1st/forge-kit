# kcli_format.py
import json
from typing import Any


def preview(payload: Any, limit: int = 200) -> str:
    serialized = json.dumps(payload, ensure_ascii=False)
    if len(serialized) > limit:
        return f"{serialized[:limit]}..."
    return serialized


def summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    ok_count = sum(1 for item in results if item.get("ok") is True)
    failed_count = len(results) - ok_count
    tools = sorted(
        {
            str(tool_name)
            for item in results
            if (tool_name := item.get("tool", ""))
        }
    )
    total_elapsed = round(
        sum(
            float(val)
            for item in results
            if isinstance((val := item.get("elapsed_s")), (int, float))
            and not isinstance(val, bool)
        ),
        2,
    )
    return {
        "ok": ok_count,
        "failed": failed_count,
        "tools": tools,
        "elapsed_s": total_elapsed,
    }


def render(results: list[dict[str, Any]], mode: str = "json") -> str:
    if mode == "json":
        return json.dumps(results, ensure_ascii=False)
    if mode == "summary":
        return json.dumps(summary(results), ensure_ascii=False)
    if mode == "text":
        lines: list[str] = []
        for item in results:
            name = item.get("tool") or item.get("name") or ""
            status = "OK" if item.get("ok") is True else "FAIL"
            exit_code = item.get("exit", item.get("exit_code", 0))
            error_msg = item.get("error") or ""
            line = f"{name}: {status} exit={exit_code} erro={error_msg}".strip()
            if line:
                lines.append(line)
        return "\n".join(lines)
    raise ValueError(f"Unsupported render mode: {mode}")
