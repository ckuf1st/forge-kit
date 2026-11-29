import json

import kcli_format
from kcli_format import preview, render, summary


def r(tool, ok=True, code=0, error=None, elapsed=1.5):
    return {"tool": tool, "ok": ok, "exit": code, "error": error,
            "elapsed_s": elapsed}


def test_preview():
    assert preview({"a": 1}, 50) == '{"a": 1}'
    assert preview({"a": "x" * 100}, 20).endswith("...")
    assert preview(None) == "null"


def test_render_json():
    out = render([r("index")])
    assert json.loads(out)[0]["tool"] == "index"


def test_render_text():
    out = render([r("index"), r("dedup", False, 3, "quebrou")], "text")
    assert out == "index: OK exit=0 erro=\ndedup: FAIL exit=3 erro=quebrou"


def test_render_summary():
    out = render([r("index"), r("dedup", False)], "summary")
    assert json.loads(out)["ok"] == 1


def test_render_modo_invalido():
    import pytest
    with pytest.raises(ValueError):
        render([], "tabela")


def test_summary_contadores():
    s = summary([r("b"), r("a"), r("a", False), {"ok": True, "elapsed_s": 0.5}])
    assert s["ok"] == 3
    assert s["failed"] == 1
    assert s["tools"] == ["a", "b"]
    assert s["elapsed_s"] == 5.0


def test_summary_vazio():
    assert summary([]) == {"ok": 0, "failed": 0, "tools": [], "elapsed_s": 0.0}
