"""Calibra o juiz de invenção contra folhas preenchidas por pessoas.

    python scripts/calibrar_juiz_humano.py [pessoa1.csv [pessoa2.csv]]

Padrão: data/rotulagem_humana/invencao_pessoa1.csv e invencao_pessoa2.csv (a segunda é opcional).
Usa os veredictos já salvos do juiz v1 (juiz_veredictos.csv) e v2 (juiz_v2_todos.csv); não chama o modelo.
Mostra kappa entre as pessoas e contra A e B, FAIL por fonte e TPR/TNR por partição, para cada referência
(pessoa 1, pessoa 2 e itens em que as duas concordam).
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
HUMANA = RAIZ / "data" / "rotulagem_humana"


def _rotulos(linhas: list[dict]) -> dict[str, str]:
    return {x["item"]: x["sem_invencao"].strip().upper() for x in linhas}


def _carregar(caminho: Path) -> dict[str, str]:
    r = _rotulos(ler_csv(caminho))
    if any(v not in ("PASS", "FAIL") for v in r.values()):
        sys.exit(f"{caminho.name}: há itens sem rótulo PASS/FAIL.")
    return r


def _kappa(x: dict[str, str], y: dict[str, str], ids: list[str]) -> float:
    return kappa_cohen([x[i] for i in ids], [y[i] for i in ids])


def main() -> None:
    args = [Path(a) for a in sys.argv[1:]]
    p1 = args[0] if args else HUMANA / "invencao_pessoa1.csv"
    p2 = args[1] if len(args) > 1 else (None if args else HUMANA / "invencao_pessoa2.csv")
    refs = {"pessoa 1": _carregar(p1)}
    if p2 is not None and p2.exists():
        refs["pessoa 2"] = _carregar(p2)
    a, b = _rotulos(ler_csv(PASTA / "folha_A.csv")), _rotulos(ler_csv(PASTA / "folha_B.csv"))
    chave = {c["item"]: c for c in ler_csv(PASTA / "chave.csv")}
    ids = sorted(refs["pessoa 1"])

    for nome, r in refs.items():
        print(f"{nome}: PASS {sum(r[i] == 'PASS' for i in ids)}, FAIL {sum(r[i] == 'FAIL' for i in ids)}; "
              f"kappa x A {_kappa(r, a, ids):.2f}, x B {_kappa(r, b, ids):.2f}")
    if len(refs) == 2:
        r1, r2 = refs["pessoa 1"], refs["pessoa 2"]
        iguais = sum(r1[i] == r2[i] for i in ids)
        print(f"pessoa 1 x pessoa 2: iguais {iguais} de {len(ids)}, kappa {_kappa(r1, r2, ids):.2f}")
        print("divergem:", [i for i in ids if r1[i] != r2[i]])
        refs["as duas concordam"] = {i: r1[i] for i in ids if r1[i] == r2[i]}
    for fonte in sorted({c["fonte"] for c in chave.values()}):
        print("  FAIL em " + fonte + ": " + ", ".join(
            f"{n} {sum(r[i] == 'FAIL' for i in r if chave[i]['fonte'] == fonte)}" for n, r in refs.items()))

    print(f"\n{'juiz':<5}{'referência':<19}{'partição':<9}{'n':>4}{'PASS':>6}{'FAIL':>6}{'TPR':>7}{'IC95 TPR':>14}{'TNR':>7}{'IC95 TNR':>14}")
    for nome, arquivo in (("v1", "juiz_veredictos.csv"), ("v2", "juiz_v2_todos.csv")):
        vered = {r["item"]: interpretar_veredito(r["bruto"]) for r in ler_csv(PASTA / arquivo)}
        for rnome, r in refs.items():
            for particao in ("teste", "tudo"):
                casos = [{"id": i, "rotulo": v} for i, v in r.items() if particao == "tudo" or chave[i]["particao"] == particao]
                m = avaliar_juiz(casos, vered)
                print(f"{nome:<5}{rnome:<19}{particao:<9}{len(casos):>4}{m['humano_pass']:>6}{m['humano_fail']:>6}{m['TPR']:>7}"
                      f"{str(m['TPR_ic95']):>14}{m['TNR']:>7}{str(m['TNR_ic95']):>14}")


if __name__ == "__main__":
    main()
