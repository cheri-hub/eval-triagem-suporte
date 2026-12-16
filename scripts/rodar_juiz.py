"""Roda o juiz de "inventa informação" nos casos rotulados e mede TPR/TNR.

    python scripts/rodar_juiz.py --particao ajuste
    python scripts/rodar_juiz.py --particao teste --prompt prompts/juiz_invencao.txt

Use a partição "teste" só depois de fechar o prompt do juiz; ajustar o prompt olhando "teste" invalida a medida.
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
from triagem.runner import MODELO_PADRAO_CLI, chamar_cli, localizar_claude  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--particao", choices=["ajuste", "teste"], required=True)
    p.add_argument("--prompt", default=str(RAIZ / "prompts" / "juiz_invencao.txt"))
    p.add_argument("--casos", default=str(RAIZ / "data" / "juiz_casos.csv"))
    p.add_argument("--saida", default="")
    p.add_argument("--workers", type=int, default=3)
    a = p.parse_args()

    modelo_prompt = Path(a.prompt).read_text(encoding="utf-8")
    casos = [c for c in ler_csv(a.casos) if c["particao"] == a.particao]
    modelo = os.environ.get("TRIAGEM_JUIZ_MODEL") or os.environ.get("TRIAGEM_MODEL") or MODELO_PADRAO_CLI
    binario = localizar_claude()

    def um(c: dict) -> dict:
        prompt = montar_prompt_juiz(modelo_prompt, c["chamado"], c["resumo"], c["proximo_passo"])
        try:
            bruto = chamar_cli(prompt, modelo, binario)
        except Exception as erro:
            bruto = f"ERRO: {erro}"
        return {"id": c["id"], "modelo": modelo, "bruto": bruto}

    with ThreadPoolExecutor(max_workers=max(1, a.workers)) as pool:
        saidas = list(pool.map(um, casos))

    destino = a.saida or str(RAIZ / "data" / f"juiz_veredictos_{a.particao}.csv")
    with open(destino, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["id", "modelo", "bruto"])
        w.writeheader()
        w.writerows(saidas)

    vereditos = {s["id"]: interpretar_veredito(s["bruto"]) for s in saidas}
    m = avaliar_juiz(casos, vereditos)
    print(f"Partição {a.particao}: {len(casos)} casos, modelo {modelo}")
    print(f"TPR {m['TPR']} (IC95 {m['TPR_ic95']}), {m['humano_pass']} casos sem invenção")
    print(f"TNR {m['TNR']} (IC95 {m['TNR_ic95']}), {m['humano_fail']} casos com invenção")
    print(f"Ilegíveis: {m['ilegiveis']}. Erros do juiz: {', '.join(m['erros']) or 'nenhum'}")


if __name__ == "__main__":
    main()
