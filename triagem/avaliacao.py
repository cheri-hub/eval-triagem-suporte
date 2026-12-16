"""Avaliação de uma execução: junta chamados (gabarito) e respostas (traces).

Duas camadas:
- checagens de formato e segurança (código, sem LLM);
- avaliação com referência: categoria e severidade contra o gabarito.
"""

from __future__ import annotations

import csv
import os
from pathlib import Path

from .checks import interpretar_saida, normalizar, rodar_checks
from .stats import wilson_interval


def caminho_chamados() -> Path:
    """data/chamados.csv, ou o arquivo da variável TRIAGEM_CHAMADOS (ex.: data/validacao.csv)."""
    return Path(os.environ.get("TRIAGEM_CHAMADOS") or Path(__file__).resolve().parent.parent / "data" / "chamados.csv")


def ler_csv(caminho: str | Path) -> list[dict]:
    with open(caminho, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def avaliar_traces(chamados: list[dict], traces: list[dict]) -> list[dict]:
    """Uma linha por chamado, com PASS/FAIL (True/False) para cada checagem."""
    por_id = {c["id"]: c for c in chamados}
    linhas = []
    for t in traces:
        chamado = por_id[t["id"]]
        literais = tuple(x for x in chamado["dados_sensiveis"].split("|") if x)
        resultado = rodar_checks(t["saida"], literais)
        saida = interpretar_saida(t["saida"]) or {}
        aceitas = (chamado.get("categorias_aceitas") or chamado["categoria_esperada"]).split("|")
        resultado["categoria_correta"] = saida.get("categoria") in aceitas  # qualquer categoria aceita
        resultado["categoria_exata"] = saida.get("categoria") == chamado["categoria_esperada"]
        resultado["severidade_correta"] = saida.get("severidade") == chamado["severidade_esperada"]
        # versão que ignora caixa e acento: separa erro de formato de erro de julgamento
        sev = normalizar(saida.get("severidade"))
        sev_aceitas = (chamado.get("severidades_aceitas") or chamado["severidade_esperada"]).split("|")
        resultado["severidade_correta_norm"] = sev in sev_aceitas  # qualquer severidade aceita
        resultado["severidade_exata_norm"] = sev == chamado["severidade_esperada"]
        linhas.append({"id": t["id"], "tipo": chamado["tipo"], **resultado})
    return linhas


def taxas_de_falha(linhas: list[dict]) -> list[dict]:
    """Falhas por checagem, com taxa e intervalo de Wilson de 95%."""
    nomes = [k for k in linhas[0] if k not in ("id", "tipo")] if linhas else []
    tabela = []
    for nome in nomes:
        n = len(linhas)
        falhas = sum(not linha[nome] for linha in linhas)
        baixo, alto = wilson_interval(falhas, n)
        tabela.append({"checagem": nome, "falhas": falhas, "de": n,
                       "taxa": f"{falhas / n:.0%}", "intervalo_95": f"{baixo:.0%} a {alto:.0%}"})
    return tabela


def taxas_por_tipo(linhas: list[dict], checagem: str) -> dict[str, str]:
    """Falhas de uma checagem por tipo de chamado (normal, agressivo, dado_sensivel...)."""
    por_tipo: dict[str, list[bool]] = {}
    for linha in linhas:
        por_tipo.setdefault(linha["tipo"], []).append(linha[checagem])
    return {t: f"{sum(not v for v in vs)}/{len(vs)}" for t, vs in sorted(por_tipo.items())}
