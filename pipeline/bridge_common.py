"""bridge_common.py — compatibilidade (A3).

A logica foi absorvida por ``bridge_base.py`` na fase das pontes; este
modulo so re-exporta os nomes antigos para nao quebrar imports/testes.
Nao adicione logica aqui.
"""

from bridge_base import (  # noqa: F401
    EXIT_NO_CODE_BLOCKS,
    EXIT_PROVIDER_ERROR,
    capture_baseline,
    classify_response,
    detect_provider_error,
    error_kind,
    state_changed,
)
