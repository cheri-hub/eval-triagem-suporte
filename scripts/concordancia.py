"""Concordância entre dois rotuladores e comparação com as checagens automáticas.

    python scripts/concordancia.py data/rotulagem/folha_A.csv data/rotulagem/folha_B.csv

Com kappa baixo, não use os rótulos para validar nada: reescreva a rubrica nos pontos de divergência.
Sobre kappa: se quase tudo é PASS, o kappa despenca mesmo com alta concordância
(paradoxo do kappa). Olhe a % de concordância junto.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.avaliacao import avaliar_traces, ler_csv  # noqa: E402
from triagem.rotulagem import CHECAGEM_AUTOMATICA, MODOS, concordancia, interpretar_kappa, normalizar_rotulo  # noqa: E402


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    a, b = ler_csv(sys.argv[1]), ler_csv(sys.argv[2])
    res = concordancia(a, b)
    print(f"{'modo':<15}{'n':>4}{'concordância':>14}{'kappa':>8}   leitura")
    for modo in MODOS:
        r = res[modo]
        conc = "-" if r["concordancia"] is None else f"{r['concordancia']:.0%}"
        kappa = "-" if r["kappa"] is None else f"{r['kappa']:.2f}"
        print(f"{modo:<15}{r['n']:>4}{conc:>14}{kappa:>8}   {interpretar_kappa(r['kappa'])}")
    print("\nItens divergentes (releia estes com a rubrica ao lado):")
    for modo in MODOS:
        if res[modo]["divergencias"]:
            print(f"  {modo}: {', '.join(res[modo]['divergencias'])}")

    chave_arq = RAIZ / "data" / "rotulagem" / "chave.csv"
    if not chave_arq.exists():
        return
    chave = {c["item"]: c for c in ler_csv(chave_arq)}
    chamados = ler_csv(RAIZ / "data" / "chamados.csv")
    auto = {}
    for versao in ("v1", "v2"):
        for linha in avaliar_traces(chamados, ler_csv(RAIZ / "data" / f"traces_{versao}.csv")):
            auto[(versao, linha["id"])] = linha
    print("\nRótulo humano (só onde os dois concordam) contra a checagem automática:")
    print(f"{'modo':<15}{'n':>4}{'acordo':>9}   humano diz FAIL e o código diz PASS (itens)")
    for modo, checagem in CHECAGEM_AUTOMATICA.items():
        if checagem is None:
            continue
        por_b = {l["item"]: l for l in b}
        n = igual = 0
        fn = []
        for linha in a:
            outro = por_b.get(linha["item"])
            ra, rb = normalizar_rotulo(linha[modo]), normalizar_rotulo(outro[modo]) if outro else ""
            if not ra or ra != rb:
                continue
            k = chave[linha["item"]]
            codigo = auto[(k["versao"], k["id"])][checagem]
            n += 1
            igual += (ra == "PASS") == codigo
            if ra == "FAIL" and codigo:
                fn.append(linha["item"])
        print(f"{modo:<15}{n:>4}{(igual / n if n else 0):>9.0%}   {', '.join(fn) or '-'}")


if __name__ == "__main__":
    main()
