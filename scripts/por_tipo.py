"""Falhas por tipo de chamado, somando várias rodadas de cada versão.

    python scripts/por_tipo.py severidade_correta_norm v2=data/traces_v2.csv,data/traces_v2_r2.csv v3=data/traces_v3.csv

Mostra onde cada versão erra. Um total parecido pode esconder trocas de erro entre tipos.
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.avaliacao import avaliar_traces, caminho_chamados, ler_csv  # noqa: E402


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    checagem = sys.argv[1]
    chamados = ler_csv(caminho_chamados())
    tabela: dict[str, dict[str, str]] = defaultdict(dict)
    totais = {}
    nomes = []
    for arg in sys.argv[2:]:
        nome, arquivos = arg.split("=", 1)
        nomes.append(nome)
        soma = defaultdict(lambda: [0, 0])
        for arquivo in arquivos.split(","):
            for linha in avaliar_traces(chamados, ler_csv(arquivo)):
                soma[linha["tipo"]][0] += not linha[checagem]
                soma[linha["tipo"]][1] += 1
        for tipo, (f, n) in soma.items():
            tabela[tipo][nome] = f"{f}/{n}"
        totais[nome] = f"{sum(f for f, _ in soma.values())}/{sum(n for _, n in soma.values())}"
    print(f"Falhas de {checagem}")
    print(f"{'tipo':<16}" + "".join(f"{n:>10}" for n in nomes))
    for tipo in sorted(tabela):
        print(f"{tipo:<16}" + "".join(f"{tabela[tipo].get(n, '-'):>10}" for n in nomes))
    print(f"{'TOTAL':<16}" + "".join(f"{totais[n]:>10}" for n in nomes))


if __name__ == "__main__":
    main()
