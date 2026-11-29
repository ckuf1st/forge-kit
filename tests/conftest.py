"""Torna os módulos do repo importáveis ao rodar pytest da raiz."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT / "pipeline", ROOT / "tools", ROOT / "tools" / "knowledge_cli"):
    if candidate.is_dir() and str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))
