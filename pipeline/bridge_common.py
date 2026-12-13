"""bridge_common.py — logica compartilhada das bridges web-chat (A3).

Antes deste modulo, cada bridge decidia sozinha se a resposta capturada era
nova: sem baseline pre-envio, um resume/followup podia capturar a resposta
anterior (estavel na tela) e sair com exit 0. Aqui ficam as tres pecas
puramente testaveis offline, usadas pelas 10 bridges:

- ``capture_baseline``: registra count/length/footers/streaming da ultima
  resposta ANTES do envio.
- ``state_changed``: so aceita estado que mudou em relacao ao baseline
  (no novo, rodape novo, tamanho diferente no mesmo no, ou streaming novo
  observado depois do envio).
- ``classify_response``: texto estavel de erro/rate-limit do provider e
  resposta sem nenhum bloco de codigo (em modo --split) nao sao sucesso:
  viram warning no meta.json e exit != 0.

Exit codes novos (os antigos 0/2/3/4/5/6 nao mudam):
    7 = erro/rate-limit do provider detectado no texto capturado
    8 = nenhum bloco de codigo aproveitavel em modo --split
"""

from __future__ import annotations

import re

EXIT_PROVIDER_ERROR = 7
EXIT_NO_CODE_BLOCKS = 8

# Sinais de erro/rate-limit do provider. So sao consultados quando nao ha
# bloco de codigo aproveitavel, para nao punir codigo gerado que apenas
# *fala* de rate limit. Texto longo tambem nao e banner de erro.
_ERROR_PATTERNS = (
    r"rate[ -]?limit",
    r"too many requests",
    r"usage limit",
    r"message limit",
    r"quota (exceeded|reached)",
    r"you'?ve reached (your|the) (limit|maximum)",
    r"try again (later|in \d+)",
    r"something went wrong",
    r"error (generating|loading) (the )?response",
    r"failed to generate",
    r"network error",
    r"limite de (uso|mensagens|requisi)",
    r"muitas solicita",
    r"tente novamente (mais tarde|em \d+)",
    r"algo deu errado",
    r"erro ao gerar",
    r"servi[cç]o indispon[ií]vel",
    r"service unavailable",
)
_RE_PROVIDER_ERROR = re.compile("|".join(_ERROR_PATTERNS), re.IGNORECASE)
_MAX_ERROR_TEXT_CHARS = 1000


def capture_baseline(page, js_state: str) -> dict | None:
    """Fotografa o estado da conversa antes do envio.

    Retorna None se a leitura falhar (pagina ainda carregando, seletor
    quebrado): nesse caso ``state_changed`` cai no comportamento legado
    (qualquer resposta presente conta), em vez de travar a bridge.
    """
    try:
        st = page.evaluate(js_state)
    except Exception:
        return None
    if not isinstance(st, dict):
        return None
    return {
        "count": int(st.get("count") or 0),
        "length": int(st.get("length") or 0),
        "footers": int(st.get("footers") or 0),
        "streaming": bool(st.get("streaming")),
    }


def state_changed(baseline: dict | None, state: dict,
                  saw_streaming: bool = False) -> bool:
    """True somente se ``state`` prova uma resposta nova vs. o baseline.

    - sem baseline (captura falhou): legado, basta haver resposta;
    - streaming novo observado apos o envio (baseline nao estava gerando)
      prova geracao nova, mesmo se o tamanho final coincidir com o antigo;
    - no de resposta novo (count maior) ou rodape novo (footers maior);
    - mesmo no com tamanho diferente (provider que reaproveita o no, ou
      ChatGPT, onde count=blocos e length=altura somada).
    """
    count = int(state.get("count") or 0)
    length = int(state.get("length") or 0)
    if baseline is None:
        return count > 0
    if saw_streaming and not baseline.get("streaming"):
        return count > 0 or length > 0
    if count > baseline["count"]:
        return True
    if int(state.get("footers") or 0) > baseline.get("footers", 0):
        return True
    return count > 0 and count == baseline["count"] and length != baseline["length"]


def detect_provider_error(text: str) -> bool:
    """True se o texto curto capturado parece banner de erro/rate-limit."""
    clean = (text or "").strip()
    if not clean or len(clean) > _MAX_ERROR_TEXT_CHARS:
        return False
    return bool(_RE_PROVIDER_ERROR.search(clean))


def classify_response(text: str, usable_files: int, split: bool) -> tuple[str | None, int]:
    """Classifica a resposta capturada: (warning, exit_code).

    ``usable_files`` e o numero de arquivos de codigo efetivamente
    escritos (inclui recuperacao de texto puro em _persist). Com codigo
    aproveitavel, e sucesso mesmo que o texto cite rate limit. Sem
    codigo: erro do provider vira exit 7; em modo --split (o loop sempre
    pede codigo), zero blocos vira exit 8. Fora do --split, resposta
    so-texto continua legitima.
    """
    if usable_files > 0:
        return None, 0
    if detect_provider_error(text):
        return "provider_error_or_rate_limit", EXIT_PROVIDER_ERROR
    if split:
        return "no_code_blocks", EXIT_NO_CODE_BLOCKS
    return None, 0
