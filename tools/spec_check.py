# spec_check.py
import argparse
import json
import sys
from pathlib import Path


def check(text: str) -> dict:
    score = 0
    issues: list[str] = []
    lower = text.lower()

    if "Escreva" in text or "Implemente" in text:
        score += 1
    else:
        issues.append("Não contém comando claro ('Escreva' ou 'Implemente').")

    if "{" in text and ":" in text:
        score += 1
    else:
        issues.append("Não define estrutura de retorno (ausência de '{' e ':').")

    if any(token in text for token in ("FileNotFoundError", "ValueError", "erro", "inválid")):
        score += 1
    else:
        issues.append("Não especifica tratamento de erro ('FileNotFoundError', 'ValueError', 'erro' ou 'inválid').")

    if "CLI" in text or "python " in text:
        score += 1
    else:
        issues.append("Não define interface de linha de comando ('CLI' ou 'python ').")

    if "biblioteca padrão" in text or "stdlib" in text:
        score += 1
    else:
        issues.append("Não restringe dependências ('biblioteca padrão' ou 'stdlib').")

    if ".py" in text or "arquivo" in text:
        score += 1
    else:
        issues.append("Não nomeia arquivo ('.py' ou 'arquivo').")

    if len(text) >= 200:
        score += 1
    else:
        issues.append("Texto muito curto (menos de 200 caracteres).")

    ambiguous_words = ("etc.", "robusto", "adequado", "melhor", "simples")
    for word in ambiguous_words:
        if word in lower:
            score -= 1
            issues.append(f"Termo ambíguo encontrado: '{word}'.")

    score = max(0, score)
    return {
        "score": score,
        "max": 7,
        "passed": score >= 5,
        "issues": issues,
    }


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Valida texto de especificação.")
    parser.add_argument("arquivo", help="Caminho para o arquivo de especificação.")
    parser.add_argument("--min", type=int, default=5, dest="min_score", help="Pontuação mínima exigida (padrão: 5).")
    args = parser.parse_args(argv)

    path = Path(args.arquivo)
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {args.arquivo}")

    content = path.read_text(encoding="utf-8")
    result = check(content)
    print(json.dumps(result, ensure_ascii=False))
    sys.exit(0 if result["score"] >= args.min_score else 1)


if __name__ == "__main__":
    main()
