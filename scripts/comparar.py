"""Compara duas execuções nos MESMOS chamados (McNemar exato por checagem).

    python scripts/comparar.py data/traces_v1.csv data/traces_v2.csv

Corrigidos = falhou na primeira e passou na segunda. Quebrados = o contrário.
Com poucos casos que mudaram, o p-valor fica grande: leia o intervalo, não só a direção.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.avaliacao import avaliar_traces, caminho_chamados, ler_csv, taxas_por_tipo  # noqa: E402
from triagem.stats import mcnemar_exato  # noqa: E402


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    chamados = ler_csv(caminho_chamados())
    a = {l["id"]: l for l in avaliar_traces(chamados, ler_csv(sys.argv[1]))}
    b = {l["id"]: l for l in avaliar_traces(chamados, ler_csv(sys.argv[2]))}
    ids = sorted(set(a) & set(b))
    print(f"{len(ids)} chamados em comum\n")
    print(f"{'checagem':<26}{'falhas A':>9}{'falhas B':>9}{'corrigidos':>11}{'quebrados':>10}{'p-valor':>9}")
    for nome in [k for k in a[ids[0]] if k not in ("id", "tipo")]:
        antes = [a[i][nome] for i in ids]
        depois = [b[i][nome] for i in ids]
        r = mcnemar_exato(antes, depois)
        print(f"{nome:<26}{antes.count(False):>9}{depois.count(False):>9}{r['corrigidos']:>11}{r['quebrados']:>10}{r['p_valor']:>9}")
    for nome in ("severidade_correta_norm", "sem_dado_sensivel"):
        print(f"\nFalhas de {nome} por tipo (A | B):")
        ta = taxas_por_tipo(list(a.values()), nome)
        tb = taxas_por_tipo(list(b.values()), nome)
        for tipo in ta:
            print(f"  {tipo:<16}{ta[tipo]:>6} | {tb.get(tipo, '-')}")


if __name__ == "__main__":
    main()
