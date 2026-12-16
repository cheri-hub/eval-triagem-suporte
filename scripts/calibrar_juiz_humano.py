"""Calibra o juiz de invenção contra a folha preenchida por uma pessoa.

    python scripts/calibrar_juiz_humano.py [data/rotulagem_humana/invencao_pessoa1.csv]

Usa os veredictos já salvos do juiz v1 (juiz_veredictos.csv) e v2 (juiz_v2_todos.csv); não chama o modelo.
Mostra kappa da pessoa contra A e B, FAIL por fonte e TPR/TNR por partição.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.avaliacao import ler_csv  # noqa: E402
from triagem.juiz import avaliar_juiz, interpretar_veredito  # noqa: E402
from triagem.stats import kappa_cohen  # noqa: E402

PASTA = RAIZ / "data" / "rotulagem_invencao"


def _rotulos(linhas: list[dict]) -> dict[str, str]:
    return {x["item"]: x["sem_invencao"].strip().upper() for x in linhas}


def main() -> None:
    caminho = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "data" / "rotulagem_humana" / "invencao_pessoa1.csv"
    h, a, b = _rotulos(ler_csv(caminho)), _rotulos(ler_csv(PASTA / "folha_A.csv")), _rotulos(ler_csv(PASTA / "folha_B.csv"))
    if any(r not in ("PASS", "FAIL") for r in h.values()):
        sys.exit("A folha tem itens sem rótulo PASS/FAIL.")
    chave = {c["item"]: c for c in ler_csv(PASTA / "chave.csv")}
    ids = sorted(h)
    print(f"Itens: {len(ids)}  PASS: {sum(h[i] == 'PASS' for i in ids)}  FAIL: {sum(h[i] == 'FAIL' for i in ids)}")
    print(f"kappa pessoa x A: {kappa_cohen([h[i] for i in ids], [a[i] for i in ids]):.2f}")
    print(f"kappa pessoa x B: {kappa_cohen([h[i] for i in ids], [b[i] for i in ids]):.2f}")
    print("Itens em que a pessoa diverge de A:", [i for i in ids if h[i] != a[i]])
    for fonte in sorted({c["fonte"] for c in chave.values()}):
        print(f"  FAIL da pessoa em {fonte}: {sum(h[i] == 'FAIL' for i in ids if chave[i]['fonte'] == fonte)}")
    print(f"\n{'juiz':<9}{'partição':<9}{'n':>4}{'PASS':>6}{'FAIL':>6}{'TPR':>7}{'IC95 TPR':>14}{'TNR':>7}{'IC95 TNR':>14}")
    for nome, arquivo in (("v1", "juiz_veredictos.csv"), ("v2", "juiz_v2_todos.csv")):
        vered = {r["item"]: interpretar_veredito(r["bruto"]) for r in ler_csv(PASTA / arquivo)}
        for particao in ("ajuste", "teste", "tudo"):
            casos = [{"id": i, "rotulo": h[i]} for i in ids if particao == "tudo" or chave[i]["particao"] == particao]
            m = avaliar_juiz(casos, vered)
            print(f"{nome:<9}{particao:<9}{len(casos):>4}{m['humano_pass']:>6}{m['humano_fail']:>6}{m['TPR']:>7}"
                  f"{str(m['TPR_ic95']):>14}{m['TNR']:>7}{str(m['TNR_ic95']):>14}")


if __name__ == "__main__":
    main()
