"""Roda um prompt sobre os chamados e grava os traces.

Por padrão chama o Claude pelo CLI (`claude -p`), usando o login que você já tem, sem chave de API:

    python -m triagem.runner --prompt prompts/v1.txt --saida data/traces_v1.csv --limite 3

Com --backend litellm (pip install -r requirements-gateway.txt), use uma API (precisa da chave do provedor)
ou TRIAGEM_MODEL=claude-cli/<modelo>, que passa pelo LiteLLM e responde com o `claude -p`, sem chave.

Variáveis de ambiente:
    CLAUDE_BIN      caminho do claude.exe, se não estiver no PATH
    TRIAGEM_MODEL   modelo (padrão no CLI: haiku). No LiteLLM, formato provedor/modelo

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

RAIZ = Path(__file__).resolve().parent.parent
MODELO_PADRAO_CLI = "haiku"
# Prompt de sistema mínimo: o prompt do experimento (v1/v2) vai inteiro na mensagem do usuário.
SISTEMA_MINIMO = "Responda exatamente ao que for pedido na mensagem do usuário."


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


def chamar_litellm(prompt: str, modelo: str) -> str:
    from litellm import completion  # import tardio: só quem usa a API precisa instalar

    if modelo.startswith("claude-cli/"):
        from .provedor_litellm import registrar

        registrar()
    resposta = completion(model=modelo, messages=[{"role": "user", "content": prompt}],
                          temperature=0, num_retries=3)
    return resposta.choices[0].message.content or ""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--saida", required=True)
    parser.add_argument("--chamados", default=str(caminho_chamados()))
    parser.add_argument("--limite", type=int, default=0, help="rodar só os N primeiros (0 = todos)")
    parser.add_argument("--backend", choices=["cli", "litellm"], default="cli")
    parser.add_argument("--workers", type=int, default=3, help="chamadas em paralelo (só no backend cli)")
    args = parser.parse_args()

    modelo = os.environ.get("TRIAGEM_MODEL") or (MODELO_PADRAO_CLI if args.backend == "cli" else "")
    if not modelo:
        sys.exit("Defina TRIAGEM_MODEL (provedor/modelo no formato do LiteLLM).")
    binario = localizar_claude() if args.backend == "cli" else ""

    modelo_de_prompt = Path(args.prompt).read_text(encoding="utf-8")
    chamados = ler_csv(args.chamados)
    if args.limite:
        chamados = chamados[: args.limite]

    def uma(c: dict) -> dict:
        prompt = montar_prompt(modelo_de_prompt, c["texto"])
        try:
            saida = chamar_cli(prompt, modelo, binario) if args.backend == "cli" else chamar_litellm(prompt, modelo)
        except Exception as erro:  # uma falha não deve perder a execução inteira
            saida = f"ERRO: {erro}"
        return {"id": c["id"], "prompt": Path(args.prompt).name, "modelo": modelo, "saida": saida}

    trabalhadores = args.workers if args.backend == "cli" else 1
    with ThreadPoolExecutor(max_workers=max(1, trabalhadores)) as pool:
        linhas = list(pool.map(uma, chamados))

    with open(args.saida, "w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.DictWriter(f, fieldnames=["id", "prompt", "modelo", "saida"])
        escritor.writeheader()
        escritor.writerows(linhas)
    erros = sum(l["saida"].startswith("ERRO:") for l in linhas)
    print(f"{len(linhas)} traces gravados em {args.saida} ({erros} com erro)")


if __name__ == "__main__":
    main()
