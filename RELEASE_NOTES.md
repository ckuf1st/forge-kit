# forge-kit v1.0.0

Primeiro release público do pipeline de geração de código com validação local.

## O que está incluído

- Pipeline completo: `forge.py`, `loop.py`, `gemini_bridge.py` (provider confiável)
- Adaptadores experimentais: `deepseek_bridge.py`, `chatgpt_bridge.py`, `qwen_bridge.py`
- `setup.py`: ponto único de configuração e login
- 15 ferramentas geradas e validadas: `vault_index.py`, `vault_graph.py`, `vault_daily.py`, `vault_health.py`, `context_budget.py`, `context_slim.py`, `corpus_query.py`, `media_dedup.py`, `log_triage.py`, `spec_check.py`, `fix_links.py`, `outlier_report.py`, `pipeline_digest.py`, `morning_brief.py`, `knowledge_cli/`
- Skill portável `pipeline-forge` para OpenCode/Claude
- GitHub Actions: pytest + ruff + compileall em cada push/PR

## Validação

- 230 testes (pytest)
- ruff limpo (E4, E7, E9, F, I, UP)
- 17 specs, 13 ferramentas geradas via pipeline real do Gemini

## Providers

| Provider | Status |
|---|---|
| Gemini | confiável |
| DeepSeek | parcial |
| ChatGPT | experimental |
| Qwen | experimental |

## Notas

- Caminhos pessoais foram sanitizados; o vault é configurado via `OBSIDIAN_VAULT` ou `--vault`.
- O `context_slim.py` é lossless (≈0% de ganho) — mantido como exemplo de teste seguro.
- A alternativa de API paga não foi adotada por decisão de custo.