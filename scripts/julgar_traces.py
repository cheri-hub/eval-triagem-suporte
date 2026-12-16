"""Aplica o juiz de "inventa informação" às respostas reais de um arquivo de traces.

    python scripts/julgar_traces.py data/traces_v4.csv --saida data/juiz_traces_v4.csv
    python scripts/julgar_traces.py data/val_v4.csv --chamados data/validacao.csv --saida data/juiz_val_v4.csv

Mostra a taxa de FAIL do juiz, o intervalo de Wilson e, se informar --tpr e --tnr, a taxa corrigida (Rogan-Gladen).
Os FAIL ficam no CSV para você LER: o juiz só vale depois de conferido contra leitura humana.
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

from triagem.avaliacao import caminho_chamados, ler_csv  # noqa: E402
from triagem.checks import interpretar_saida  # noqa: E402
from triagem.juiz import interpretar_veredito, montar_prompt_juiz  # noqa: E402
from triagem.runner import MODELO_PADRAO_CLI, chamar_cli, localizar_claude  # noqa: E402
from triagem.stats import rogan_gladen, wilson_interval  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("traces")
    p.add_argument("--chamados", default=str(caminho_chamados()))
    p.add_argument("--prompt", default=str(RAIZ / "prompts" / "juiz_invencao.txt"))
    p.add_argument("--saida", required=True)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--tpr", type=float)
    p.add_argument("--tnr", type=float)
    a = p.parse_args()

    modelo_prompt = Path(a.prompt).read_text(encoding="utf-8")
    textos = {c["id"]: c["texto"] for c in ler_csv(a.chamados)}
    modelo = os.environ.get("TRIAGEM_JUIZ_MODEL") or os.environ.get("TRIAGEM_MODEL") or MODELO_PADRAO_CLI
    binario = localizar_claude()

    itens = []
    for t in ler_csv(a.traces):
        saida = interpretar_saida(t["saida"])
        if not saida:  # sem JSON válido não há o que julgar (já falha nas checagens de formato)
            continue
        itens.append((t["id"], saida))

    def um(item) -> dict:
        id_, s = item
        prompt = montar_prompt_juiz(modelo_prompt, textos[id_], str(s.get("resumo", "")), str(s.get("proximo_passo", "")))
        try:
            bruto = chamar_cli(prompt, modelo, binario)
        except Exception as erro:
            bruto = f"ERRO: {erro}"
        v = interpretar_veredito(bruto)
        return {"id": id_, "veredito": {True: "PASS", False: "FAIL", None: "ILEGIVEL"}[v], "resumo": s.get("resumo", ""),
                "proximo_passo": s.get("proximo_passo", ""), "bruto": bruto}

    with ThreadPoolExecutor(max_workers=max(1, a.workers)) as pool:
        linhas = list(pool.map(um, itens))
    with open(a.saida, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["id", "veredito", "resumo", "proximo_passo", "bruto"])
        w.writeheader()
        w.writerows(linhas)

    n = len(linhas)
    fails = sum(l["veredito"] == "FAIL" for l in linhas)
    ileg = sum(l["veredito"] == "ILEGIVEL" for l in linhas)
    baixo, alto = wilson_interval(fails, n)
    print(f"{n} respostas julgadas; FAIL (inventa): {fails} ({fails / n:.1%}, IC95 {baixo:.1%} a {alto:.1%}); ilegíveis: {ileg}")
    if a.tpr is not None and a.tnr is not None:
        pass_obs = 1 - fails / n
        print(f"Taxa de PASS observada {pass_obs:.1%}; corrigida (Rogan-Gladen) {rogan_gladen(pass_obs, a.tpr, a.tnr):.1%}")


if __name__ == "__main__":
    main()
