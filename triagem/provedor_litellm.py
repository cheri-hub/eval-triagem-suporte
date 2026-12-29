"""Provedor customizado do LiteLLM que responde com `claude -p` (sem chave de API).

O LiteLLM é dependência opcional (requirements-gateway.txt); ele só é importado em `registrar()`.
Depois de registrar, use modelos no formato `claude-cli/<nome do modelo>`.

O custo (`_hidden_params["custo_cli_usd"]`) é a estimativa a preço de lista que o CLI devolve,
não uma fatura. Os tokens de entrada incluem o que o próprio CLI acrescenta ao pedido.
"""

from __future__ import annotations

import subprocess

from .runner import SISTEMA_MINIMO, chamar_cli_dado, localizar_claude

NOME = "claude-cli"


def uso_do_cli(dado: dict) -> tuple[int, int]:
    """(tokens de entrada, tokens de saída); a entrada soma os tokens de cache."""
    uso = dado.get("usage") or {}
    entrada = sum(uso.get(k, 0) for k in
                  ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return entrada, uso.get("output_tokens", 0)


def registrar() -> None:
    """Registra o provedor no LiteLLM. Pode ser chamada mais de uma vez."""
    import litellm

    if any(p["provider"] == NOME for p in litellm.custom_provider_map):
        return

    class ClaudeCLI(litellm.CustomLLM):
        def completion(self, model, messages, model_response, timeout=None, **kwargs):
            nome = model.split("/")[-1]
            sistema = "\n".join(m["content"] for m in messages if m["role"] == "system")
            prompt = "\n".join(m["content"] for m in messages if m["role"] != "system")
            segundos = timeout if isinstance(timeout, (int, float)) else 180
            try:
                dado = chamar_cli_dado(prompt, nome, localizar_claude(), segundos,
                                       sistema or SISTEMA_MINIMO)
            except subprocess.TimeoutExpired:
                raise litellm.Timeout("claude -p estourou o tempo", model=nome, llm_provider=NOME)
            except RuntimeError as erro:
                raise litellm.APIError(500, str(erro), NOME, nome)
            entrada, saida = uso_do_cli(dado)
            model_response.choices[0].message.content = dado.get("result") or ""
            model_response.model = nome
            model_response.usage = litellm.Usage(prompt_tokens=entrada, completion_tokens=saida,
                                                 total_tokens=entrada + saida)
            model_response._hidden_params["response_cost"] = dado.get("total_cost_usd")
            model_response._hidden_params["custo_cli_usd"] = dado.get("total_cost_usd")
            return model_response

    litellm.custom_provider_map.append({"provider": NOME, "custom_handler": ClaudeCLI()})
