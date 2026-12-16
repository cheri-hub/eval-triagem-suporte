"""Calibra o juiz de "inventa informação" contra a rotulagem ampliada (data/rotulagem_invencao).

    python scripts/calibrar_juiz.py              # roda o juiz nos 90 itens (ou reusa juiz_veredictos.csv) e reporta
    python scripts/calibrar_juiz.py --refazer    # força rodar o juiz de novo

Mostra: concordância (kappa) entre as folhas A e B, e TPR/TNR do juiz por partição (ajuste/teste)
contra A, contra B e só onde A e B concordam. Abra a chave só depois de as duas folhas estarem prontas.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.avaliacao import ler_csv  # noqa: E402
from triagem.juiz import avaliar_juiz, interpretar_veredito, montar_prompt_juiz  # noqa: E402
from triagem.rotulagem import interpretar_kappa  # noqa: E402
from triagem.runner import MODELO_PADRAO_CLI, chamar_cli, localizar_claude  # noqa: E402
from triagem.stats import kappa_cohen  # noqa: E402

PASTA = RAIZ / "data" / "rotulagem_invencao"


def rodar_juiz(folha: list[dict], prompt_path: Path, destino: Path) -> dict[str, bool | None]:
    modelo_prompt = prompt_path.read_text(encoding="utf-8")
    modelo = os.environ.get("TRIAGEM_JUIZ_MODEL") or MODELO_PADRAO_CLI
    binario = localizar_claude()

    def um(l: dict) -> dict:
        p = montar_prompt_juiz(modelo_prompt, l["chamado"], l["resposta_resumo"], l["resposta_proximo_passo"])
        try:
            bruto = chamar_cli(p, modelo, binario)
        except Exception as erro:
            bruto = f"ERRO: {erro}"
        return {"item": l["item"], "modelo": modelo, "bruto": bruto}

    with ThreadPoolExecutor(max_workers=3) as pool:
        saidas = list(pool.map(um, folha))
    with open(destino, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["item", "modelo", "bruto"])
        w.writeheader()
        w.writerows(saidas)
    return {s["item"]: interpretar_veredito(s["bruto"]) for s in saidas}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--refazer", action="store_true")
    p.add_argument("--prompt", default=str(RAIZ / "prompts" / "juiz_invencao.txt"))
    p.add_argument("--veredictos", default=str(PASTA / "juiz_veredictos.csv"))
    p.add_argument("--so-ajuste", action="store_true", help="avalia só a partição de ajuste")
    a = p.parse_args()

    A, B = ler_csv(PASTA / "folha_A.csv"), ler_csv(PASTA / "folha_B.csv")
    chave = {c["item"]: c for c in ler_csv(PASTA / "chave.csv")}
    if a.so_ajuste:  # enquanto o prompt do juiz estiver sendo ajustado, não toque nos itens de teste
        A = [x for x in A if chave[x["item"]]["particao"] == "ajuste"]
        B = [x for x in B if chave[x["item"]]["particao"] == "ajuste"]
    ra = [x["sem_invencao"].strip().upper() for x in A]
    rb = [x["sem_invencao"].strip().upper() for x in B]
    if "" in ra + rb:
        sys.exit("Há itens sem rótulo nas folhas.")

    k = kappa_cohen(ra, rb)
    conc = sum(x == y for x, y in zip(ra, rb)) / len(ra)
    print(f"Concordância A x B em sem_invencao: {conc:.0%}, kappa {k:.2f} ({interpretar_kappa(k)})")
    print(f"FAIL em A: {ra.count('FAIL')}, em B: {rb.count('FAIL')} de {len(ra)}\n")

    destino = Path(a.veredictos)
    if destino.exists() and not a.refazer:
        vered = {r["item"]: interpretar_veredito(r["bruto"]) for r in ler_csv(destino)}
    else:
        vered = rodar_juiz(A, Path(a.prompt), destino)

    refs = {"A": {x["item"]: x["sem_invencao"].strip().upper() for x in A},
            "B": {x["item"]: x["sem_invencao"].strip().upper() for x in B}}
    refs["A=B"] = {i: r for i, r in refs["A"].items() if r == refs["B"][i]}
    print(f"{'partição':<9}{'referência':<11}{'n':>4}{'PASS':>6}{'FAIL':>6}{'TPR':>7}{'IC95 TPR':>14}{'TNR':>7}{'IC95 TNR':>14}")
    for particao in ("ajuste", "teste", "tudo"):
        for nome, ref in refs.items():
            casos = [{"id": i, "rotulo": r} for i, r in ref.items() if particao == "tudo" or chave[i]["particao"] == particao]
            if not casos:
                continue
            m = avaliar_juiz(casos, vered)
            print(f"{particao:<9}{nome:<11}{len(casos):>4}{m['humano_pass']:>6}{m['humano_fail']:>6}{m['TPR']:>7}"
                  f"{str(m['TPR_ic95']):>14}{m['TNR']:>7}{str(m['TNR_ic95']):>14}")
    print("\nPor fonte (referência A, todos os itens): FAIL humano e FAIL do juiz")
    for fonte in sorted({c["fonte"] for c in chave.values()}):
        itens = [i for i in refs["A"] if chave[i]["fonte"] == fonte]
        h = sum(refs["A"][i] == "FAIL" for i in itens)
        j = sum(vered[i] is False for i in itens)
        print(f"  {fonte:<11} n={len(itens)}  humano FAIL={h}  juiz FAIL={j}")


if __name__ == "__main__":
    main()
