"""Prepara a rotulagem ampliada só do modo "inventa informação" (90 itens).

Fontes (30 chamados do conjunto de validação sorteados em cada uma, seed 21):
  val_v4 (rodada 1), val_v2 (rodada 1) e val_elicit (prompt que INCENTIVA a invenção, para ter
  casos positivos suficientes; é um teste de estresse, não o assistente real).
Partição por chamado: 20 de 60 chamados vão para "ajuste" (podem orientar o prompt do juiz) e 40 para
"teste" (nunca usar para ajustar). Cria folha_A.csv, folha_B.csv (cegas) e chave.csv em data/rotulagem_invencao.

    python scripts/preparar_rotulagem_invencao.py
"""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.avaliacao import ler_csv  # noqa: E402
from triagem.checks import interpretar_saida  # noqa: E402

PASTA = RAIZ / "data" / "rotulagem_invencao"
FONTES = {"val_v4": "val_v4.csv", "val_v2": "val_v2.csv", "val_elicit": "val_elicit.csv"}
POR_FONTE = 30
SEED = 21


def main() -> None:
    if (PASTA / "chave.csv").exists():
        sys.exit("A rotulagem já foi preparada; não sobrescrevo.")
    rng = random.Random(SEED)
    textos = {c["id"]: c["texto"] for c in ler_csv(RAIZ / "data" / "validacao.csv")}
    ids = sorted(textos)
    embaralhados = ids[:]
    rng.shuffle(embaralhados)
    ajuste = set(embaralhados[:20])

    itens = []
    for fonte, arquivo in FONTES.items():
        validos = []
        for t in ler_csv(RAIZ / "data" / arquivo):
            s = interpretar_saida(t["saida"])
            if s and s.get("resumo") and s.get("proximo_passo"):
                validos.append((t["id"], str(s["resumo"]), str(s["proximo_passo"])))
        for id_, resumo, passo in rng.sample(validos, POR_FONTE):
            itens.append({"id": id_, "fonte": fonte, "resumo": resumo, "passo": passo})
    rng.shuffle(itens)

    PASTA.mkdir(exist_ok=True)
    campos = ["item", "chamado", "resposta_resumo", "resposta_proximo_passo", "sem_invencao", "observacao"]
    linhas, chave = [], []
    for i, it in enumerate(itens, 1):
        item = f"I{i:02d}"
        linhas.append({"item": item, "chamado": textos[it["id"]], "resposta_resumo": it["resumo"],
                       "resposta_proximo_passo": it["passo"], "sem_invencao": "", "observacao": ""})
        chave.append({"item": item, "id": it["id"], "fonte": it["fonte"],
                      "particao": "ajuste" if it["id"] in ajuste else "teste"})
    for nome in ("folha_A.csv", "folha_B.csv"):
        with open(PASTA / nome, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=campos)
            w.writeheader()
            w.writerows(linhas)
    with open(PASTA / "chave.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["item", "id", "fonte", "particao"])
        w.writeheader()
        w.writerows(chave)
    print(f"{len(linhas)} itens em {PASTA}")


if __name__ == "__main__":
    main()
