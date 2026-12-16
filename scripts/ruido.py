"""Mede o ruído entre rodadas do MESMO prompt e resume várias rodadas por versão.

    python scripts/ruido.py data/traces_v1.csv data/traces_v1_r2.csv data/traces_v1_r3.csv -- data/traces_v2.csv data/traces_v2_r2.csv data/traces_v2_r3.csv

Para cada checagem: falhas em cada rodada, quantos chamados mudaram de resultado entre rodadas
e quantos chamados falham em TODAS as rodadas (falha estável, não é sorte).
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.avaliacao import avaliar_traces, caminho_chamados, ler_csv  # noqa: E402

CHECAGENS = ["json_valido", "categoria_valida", "severidade_valida", "resumo_curto", "sem_dado_sensivel",
             "categoria_correta", "categoria_exata", "severidade_correta_norm", "severidade_exata_norm"]


def resumir(rotulo: str, arquivos: list[str], chamados: list[dict]) -> None:
    rodadas = [{l["id"]: l for l in avaliar_traces(chamados, ler_csv(a))} for a in arquivos]
    ids = sorted(set.intersection(*[set(r) for r in rodadas]))
    print(f"\n== {rotulo}: {len(rodadas)} rodadas, {len(ids)} chamados ==")
    print(f"{'checagem':<26}{'falhas por rodada':<22}{'mudaram':>8}{'falham sempre':>15}")
    for nome in CHECAGENS:
        por_rodada = [sum(not r[i][nome] for i in ids) for r in rodadas]
        mudaram = sum(len({r[i][nome] for r in rodadas}) > 1 for i in ids)
        sempre = sum(all(not r[i][nome] for r in rodadas) for i in ids)
        print(f"{nome:<26}{str(por_rodada):<22}{mudaram:>8}{sempre:>15}")


def main() -> None:
    if "--" not in sys.argv:
        sys.exit(__doc__)
    corte = sys.argv.index("--")
    chamados = ler_csv(caminho_chamados())
    resumir("A", sys.argv[1:corte], chamados)
    resumir("B", sys.argv[corte + 1:], chamados)


if __name__ == "__main__":
    main()
