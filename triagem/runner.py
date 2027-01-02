"""Roda um prompt sobre os chamados e grava os traces.

Por padrão chama o Claude pelo CLI (`claude -p`), usando o login que você já tem, sem chave de API:

    python -m triagem.runner --prompt prompts/v1.txt --saida data/traces_v1.csv --limite 3

Com --backend litellm (pip install -r requirements-gateway.txt), use uma API (precisa da chave do provedor)
ou TRIAGEM_MODEL=claude-cli/<modelo>, que passa pelo LiteLLM e responde com o `claude -p`, sem chave.

Opcional: --banco uso.db grava um log de cada chamada; com ele, --cache responde pedidos idênticos
sem chamar o modelo e --limite-custo recusa chamadas depois do gasto do dia (ver triagem/registro.py).
Com --reserva <modelo>, uma falha é repetida e depois vai para a reserva (ver triagem/roteamento.py).

Variáveis de ambiente:
    CLAUDE_BIN      caminho do claude.exe, se não estiver no PATH
    TRIAGEM_MODEL   modelo (padrão no CLI: haiku). No LiteLLM, formato provedor/modelo
    TRIAGEM_USUARIO usuário do log e do limite (padrão: local)

Limites desta versão: o CLI não permite fixar temperatura, então duas rodadas do mesmo prompt
podem diferir um pouco. Cada chamada abre um processo, então o conjunto de 100 leva alguns minutos.
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .avaliacao import caminho_chamados, ler_csv
from .registro import Registro, conferir
from .roteamento import descrever, resposta_de_triagem, rotear

RAIZ = Path(__file__).resolve().parent.parent
MODELO_PADRAO_CLI = "haiku"
# Prompt de sistema mínimo: o prompt do experimento (v1/v2) vai inteiro na mensagem do usuário.
SISTEMA_MINIMO = "Responda exatamente ao que for pedido na mensagem do usuário."
# O custo é estimativa a preço de lista, não fatura. No backend cli os tokens de entrada
# incluem o que o próprio CLI acrescenta ao pedido.
MEDIDAS = ("tokens_entrada", "tokens_saida", "custo_estimado_usd")


def montar_prompt(modelo_de_prompt: str, texto_chamado: str) -> str:
    # replace em vez de format: o prompt v2 tem chaves de JSON no exemplo
    return modelo_de_prompt.replace("{chamado}", texto_chamado)


def localizar_claude() -> str:
    """CLAUDE_BIN, depois o PATH, depois o claude.exe embutido no app Claude para desktop (Windows)."""
    if os.environ.get("CLAUDE_BIN"):
        return os.environ["CLAUDE_BIN"]
    achado = shutil.which("claude")
    if achado:
        return achado
    base = os.environ.get("LOCALAPPDATA", "")
    candidatos = glob.glob(os.path.join(base, "Claude-Data", "*", "claude-code", "*", "*", "claude.exe"))
    if candidatos:
        return max(candidatos, key=os.path.getmtime)
    raise FileNotFoundError("claude não encontrado: coloque no PATH ou defina CLAUDE_BIN")


def chamar_cli(prompt: str, modelo: str, binario: str, tempo_limite: int = 180) -> str:
    """Só o texto da resposta."""
    return chamar_cli_dado(prompt, modelo, binario, tempo_limite).get("result") or ""


def uso_do_cli(dado: dict) -> tuple[int, int]:
    """(tokens de entrada, tokens de saída); a entrada soma os tokens de cache."""
    uso = dado.get("usage") or {}
    entrada = sum(uso.get(k, 0) for k in
                  ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return entrada, uso.get("output_tokens", 0)


def medidas(entrada, saida, custo) -> dict:
    """Colunas de uso do trace; valor desconhecido fica vazio, não zero."""
    return {c: "" if v is None else v for c, v in zip(MEDIDAS, (entrada, saida, custo))}


def chamar_cli_dado(prompt: str, modelo: str, binario: str, tempo_limite: int = 180,
                    sistema: str = SISTEMA_MINIMO) -> dict:
    """Uma chamada não interativa, sem ferramentas e sem sessão salva. Devolve o JSON do CLI."""
    comando = [
        binario, "-p", "--output-format", "json",
        "--no-session-persistence", "--tools", "", "--disable-slash-commands",
        "--strict-mcp-config", "--system-prompt", sistema, "--model", modelo,
    ]
    # cwd neutro: evita carregar o CLAUDE.md e a memória do projeto
    with tempfile.TemporaryDirectory() as pasta:
        r = subprocess.run(comando, input=prompt, capture_output=True, text=True,
                           encoding="utf-8", cwd=pasta, timeout=tempo_limite)
    try:
        dado = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"claude saiu com código {r.returncode}: {(r.stderr or r.stdout)[:300]}")
    if r.returncode != 0 or dado.get("is_error"):
        motivo = str(dado.get("result") or r.stderr)[:300]
        if "Not logged in" in motivo:
            motivo += f" (rode: & '{binario}' auth login)"
        raise RuntimeError(f"claude devolveu erro: {motivo}")
    return dado


def chamar_litellm(prompt: str, modelo: str, tempo_limite: float | None = None,
                   repeticoes: int = 3) -> tuple[str, dict]:
    """(texto da resposta, colunas de uso)."""
    from litellm import completion  # import tardio: só quem usa a API precisa instalar

    if modelo.startswith("claude-cli/"):
        from .provedor_litellm import registrar

        registrar()
    resposta = completion(model=modelo, messages=[{"role": "user", "content": prompt}],
                          temperature=0, num_retries=repeticoes,
                          **({"timeout": tempo_limite} if tempo_limite else {}))
    uso = getattr(resposta, "usage", None)
    custo = (getattr(resposta, "_hidden_params", None) or {}).get("response_cost")
    return (resposta.choices[0].message.content or "",
            medidas(getattr(uso, "prompt_tokens", None), getattr(uso, "completion_tokens", None), custo))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--saida", required=True)
    parser.add_argument("--chamados", default=str(caminho_chamados()))
    parser.add_argument("--limite", type=int, default=0, help="rodar só os N primeiros (0 = todos)")
    parser.add_argument("--backend", choices=["cli", "litellm"], default="cli")
    parser.add_argument("--workers", type=int, default=3, help="chamadas em paralelo (só no backend cli)")
    parser.add_argument("--banco", help="arquivo SQLite com o log das chamadas (ex.: uso.db)")
    parser.add_argument("--cache", action="store_true",
                        help="responder pedido idêntico pelo banco; não use em rodadas de avaliação")
    parser.add_argument("--limite-custo", type=float, help="US$ por usuário e por dia (estimativa)")
    parser.add_argument("--usuario", default=os.environ.get("TRIAGEM_USUARIO") or "local")
    parser.add_argument("--reserva", help="modelo da rota reserva; liga o retry e o fallback")
    parser.add_argument("--repeticoes", type=int, help="repetições na rota principal (padrão: 1)")
    parser.add_argument("--tempo-limite", type=float,
                        help="segundos por chamada (padrão: 60 com --reserva; sem ela, o de antes)")
    args = parser.parse_args()
    if args.repeticoes is not None and not args.reserva:
        parser.error("--repeticoes precisa de --reserva")
    if not args.banco and (args.cache or args.limite_custo is not None):
        parser.error("--cache e --limite-custo precisam de --banco")

    modelo =os.environ.get("TRIAGEM_MODEL") or (MODELO_PADRAO_CLI if args.backend == "cli" else "")
    if not modelo:
        sys.exit("Defina TRIAGEM_MODEL (provedor/modelo no formato do LiteLLM).")
    binario = localizar_claude() if args.backend == "cli" else ""

    modelo_de_prompt = Path(args.prompt).read_text(encoding="utf-8")
    chamados = ler_csv(args.chamados)
    if args.limite:
        chamados = chamados[: args.limite]

    registro = Registro(args.banco, args.usuario, args.limite_custo, args.cache) if args.banco else None
    sistema = SISTEMA_MINIMO if args.backend == "cli" else ""

    tempo = args.tempo_limite or (60 if args.reserva else None)
    repeticoes = 1 if args.repeticoes is None else args.repeticoes

    def chamar(prompt: str, alvo: str) -> tuple[str, dict]:
        if args.backend == "litellm":
            # com reserva, quem repete é o roteamento: assim o log conta todas as tentativas
            return chamar_litellm(prompt, alvo, tempo, 0 if args.reserva else 3)
        dado = chamar_cli_dado(prompt, alvo, binario, tempo or 180)
        return dado.get("result") or "", medidas(*uso_do_cli(dado), dado.get("total_cost_usd"))

    def pedir(prompt, chamado_id, alvo, rota="principal", tentativa=1, validar=None):
        if registro:
            return registro.chamar(args.backend, alvo, sistema, prompt, chamado_id,
                                   lambda: chamar(prompt, alvo), rota, tentativa, validar)
        saida, uso = chamar(prompt, alvo)
        conferir(saida, uso, validar)
        return saida, uso

    def uma(c: dict) -> dict:
        prompt = montar_prompt(modelo_de_prompt, c["texto"])
        uso = medidas(None, None, None)
        usado = modelo
        try:
            if args.reserva:
                rotas = [("principal", modelo, 1 + repeticoes), ("reserva", args.reserva, 1)]
                saida, uso, usado = rotear(rotas, lambda rota, alvo, tentativa: pedir(
                    prompt, c["id"], alvo, rota, tentativa, resposta_de_triagem))
            else:
                saida, uso = pedir(prompt, c["id"], modelo)
        except Exception as erro:  # uma falha não deve perder a execução inteira
            saida = f"ERRO: {descrever(erro)}"
        return {"id": c["id"], "prompt": Path(args.prompt).name, "modelo": usado, "saida": saida, **uso}

    trabalhadores = args.workers if args.backend == "cli" else 1
    with ThreadPoolExecutor(max_workers=max(1, trabalhadores)) as pool:
        linhas = list(pool.map(uma, chamados))

    with open(args.saida, "w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.DictWriter(f, fieldnames=["id", "prompt", "modelo", "saida", *MEDIDAS])
        escritor.writeheader()
        escritor.writerows(linhas)
    erros = sum(l["saida"].startswith("ERRO:") for l in linhas)
    print(f"{len(linhas)} traces gravados em {args.saida} ({erros} com erro)")


if __name__ == "__main__":
    main()
