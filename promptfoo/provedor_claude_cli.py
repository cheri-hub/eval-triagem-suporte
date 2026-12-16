"""Provedor Python do Promptfoo: chama o Claude pelo CLI, reaproveitando triagem.runner.

Configuração (config do provedor no YAML):
  prompt: caminho do prompt (ex.: prompts/v4.txt), relativo à raiz do projeto
  modelo: alias do modelo (padrão: haiku)
O texto do chamado vem da variável `texto` do caso de teste.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.runner import chamar_cli, localizar_claude, montar_prompt, MODELO_PADRAO_CLI  # noqa: E402


def call_api(prompt, options, context):
    cfg = (options or {}).get("config", {}) or {}
    caminho = RAIZ / cfg.get("prompt", "prompts/v4.txt")
    modelo = cfg.get("modelo", MODELO_PADRAO_CLI)
    texto = (context or {}).get("vars", {}).get("texto", prompt)
    modelo_de_prompt = caminho.read_text(encoding="utf-8")
    try:
        saida = chamar_cli(montar_prompt(modelo_de_prompt, texto), modelo, localizar_claude())
    except Exception as erro:  # o Promptfoo registra o erro no caso
        return {"error": str(erro)}
    return {"output": saida}
