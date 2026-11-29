"""Torna os módulos do repo importáveis ao rodar pytest da raiz."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
paths = [str(p) for p in (ROOT / "pipeline", ROOT / "tools",
                          ROOT / "tools" / "knowledge_cli") if p.is_dir()]
for candidate in paths:
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

# Subprocessos dos testes (ex.: CLI via `python -c`) precisam herdar o mesmo path.
os.environ["PYTHONPATH"] = os.pathsep.join(
    paths + [os.environ.get("PYTHONPATH", "")]
).rstrip(os.pathsep)
