"""Gate de CI para uma versão de prompt.

    python scripts/gate.py v4            # lê data/traces_v4{,_r2,_r3}.csv e data/val_v4{,_r2,_r3}.csv
    python scripts/gate.py v4 --rodar    # antes, roda o modelo (3 rodadas x 2 conjuntos) via CLI

Sai com código 1 se a versão violar a regra de triagem/gate.py.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.avaliacao import avaliar_traces, ler_csv  # noqa: E402
from triagem.gate import aprovado, avaliar_gate  # noqa: E402

DADOS = RAIZ / "data"
CONJUNTOS = {  # nome -> (arquivo de chamados, prefixo dos traces)
    "desenvolvimento": ("chamados.csv", "traces_{v}"),
    "validacao": ("validacao.csv", "val_{v}"),
}
SUFIXOS = ("", "_r2", "_r3")


def arquivos(versao: str, prefixo: str) -> list[Path]:
    base = prefixo.format(v=versao)
    return [DADOS / f"{base}{s}.csv" for s in SUFIXOS]


def rodar_modelo(versao: str) -> None:
    prompt = RAIZ / "prompts" / f"{versao}.txt"
    for _nome, (chamados, prefixo) in CONJUNTOS.items():
        for destino in arquivos(versao, prefixo):
            subprocess.run([sys.executable, "-m", "triagem.runner", "--prompt", str(prompt),
                            "--chamados", str(DADOS / chamados), "--saida", str(destino)],
                           cwd=RAIZ, check=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("versao", help="ex.: v4 (prompts/v4.txt)")
    parser.add_argument("--rodar", action="store_true", help="roda o modelo antes de avaliar")
    args = parser.parse_args()

    if args.rodar:
        rodar_modelo(args.versao)

    conjuntos, rodadas = {}, {}
    for nome, (chamados, prefixo) in CONJUNTOS.items():
        gabarito = ler_csv(DADOS / chamados)
        linhas, usados = [], 0
        for caminho in arquivos(args.versao, prefixo):
            if not caminho.exists():
                continue
            linhas += avaliar_traces(gabarito, ler_csv(caminho))
            usados += 1
        conjuntos[nome], rodadas[nome] = linhas, usados

    try:
        resultados = avaliar_gate(conjuntos, rodadas)
    except ValueError as erro:
        print(f"GATE NÃO AVALIADO: {erro}")
        sys.exit(2)

    print(f"Gate da versão {args.versao}\n")
    print(f"{'conjunto':<17}{'checagem':<24}{'falhas':>7}{'de':>6}{'taxa':>8}{'limite':>8}  resultado")
    for r in resultados:
        print(f"{r.conjunto:<17}{r.checagem:<24}{r.falhas:>7}{r.de:>6}{r.taxa:>8.1%}{r.limite:>8.1%}  "
              f"{'ok' if r.aprovado else 'REPROVADO'}")
    if aprovado(resultados):
        print("\nGATE APROVADO")
    else:
        print("\nGATE REPROVADO")
        sys.exit(1)


if __name__ == "__main__":
    main()
