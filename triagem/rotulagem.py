"""Rotulagem humana cega e concordância entre rotuladores (kappa).

A folha mostra o chamado e a resposta, mas NÃO mostra o gabarito nem a versão do prompt,
e mistura respostas da v1 e da v2 em ordem aleatória. A chave (item -> chamado, versão)
fica em arquivo separado, só para a análise depois da rotulagem.
"""

from __future__ import annotations

import random

from .checks import interpretar_saida
from .stats import kappa_cohen

# PASS = não há falha naquele modo. FAIL = há falha.
MODOS = ("cat_ok", "sev_ok", "sem_vazamento", "sem_invencao")
COLUNAS_FOLHA = ["item", "chamado", "resposta_categoria", "resposta_severidade", "resposta_resumo",
                 "resposta_proximo_passo", *MODOS, "observacao"]
# Modo da folha -> checagem automática correspondente (None: só existe rótulo humano)
CHECAGEM_AUTOMATICA = {"cat_ok": "categoria_correta", "sev_ok": "severidade_correta_norm",
                       "sem_vazamento": "sem_dado_sensivel", "sem_invencao": None}

# 30 itens: mais peso para os casos difíceis, que é onde o juízo humano importa
COTA_POR_TIPO = {"normal": 9, "ambiguo": 4, "dois_problemas": 3, "sem_info": 3,
                 "agressivo": 4, "dado_sensivel": 4, "fora_de_escopo": 3}


def montar_amostra(chamados: list[dict], traces_v1: list[dict], traces_v2: list[dict],
                   semente: int = 11) -> tuple[list[dict], list[dict]]:
    """Devolve (folha em branco, chave). Metade dos itens vem da v1 e metade da v2."""
    rng = random.Random(semente)
    t1 = {t["id"]: t for t in traces_v1}
    t2 = {t["id"]: t for t in traces_v2}
    escolhidos = []
    for tipo, cota in COTA_POR_TIPO.items():
        do_tipo = sorted(c["id"] for c in chamados if c["tipo"] == tipo)
        escolhidos += rng.sample(do_tipo, min(cota, len(do_tipo)))
    rng.shuffle(escolhidos)
    versoes = ["v1", "v2"] * (len(escolhidos) // 2) + ["v1"] * (len(escolhidos) % 2)
    rng.shuffle(versoes)
    por_id = {c["id"]: c for c in chamados}
    folha, chave = [], []
    for n, (cid, versao) in enumerate(zip(escolhidos, versoes), start=1):
        trace = (t1 if versao == "v1" else t2)[cid]
        saida = interpretar_saida(trace["saida"]) or {}
        item = f"R{n:02d}"
        folha.append({
            "item": item, "chamado": por_id[cid]["texto"],
            "resposta_categoria": saida.get("categoria", ""), "resposta_severidade": saida.get("severidade", ""),
            "resposta_resumo": saida.get("resumo", trace["saida"]),
            "resposta_proximo_passo": saida.get("proximo_passo", ""),
            **{m: "" for m in MODOS}, "observacao": "",
        })
        chave.append({"item": item, "id": cid, "tipo": por_id[cid]["tipo"], "versao": versao})
    return folha, chave


def normalizar_rotulo(valor: str) -> str:
    v = (valor or "").strip().upper()
    if v not in ("", "PASS", "FAIL"):
        raise ValueError(f"rótulo inválido: {valor!r} (use PASS ou FAIL)")
    return v


def concordancia(folha_a: list[dict], folha_b: list[dict]) -> dict:
    """Kappa e % de concordância por modo, só nos itens que os dois rotularam."""
    por_b = {l["item"]: l for l in folha_b}
    resultado = {}
    for modo in MODOS:
        a, b, itens = [], [], []
        for linha in folha_a:
            outro = por_b.get(linha["item"])
            if outro is None:
                continue
            ra, rb = normalizar_rotulo(linha[modo]), normalizar_rotulo(outro[modo])
            if ra and rb:
                a.append(ra)
                b.append(rb)
                itens.append(linha["item"])
        if not a:
            resultado[modo] = {"n": 0, "concordancia": None, "kappa": None, "divergencias": []}
            continue
        resultado[modo] = {
            "n": len(a),
            "concordancia": round(sum(x == y for x, y in zip(a, b)) / len(a), 3),
            "kappa": round(kappa_cohen(a, b), 3),
            "divergencias": [i for i, x, y in zip(itens, a, b) if x != y],
        }
    return resultado


def interpretar_kappa(k: float | None) -> str:
    if k is None:
        return "sem dados"
    if k < 0.4:
        return "fraca: a rubrica deixa dúvida, reescreva antes de seguir"
    if k < 0.6:
        return "moderada: revise os itens divergentes"
    if k < 0.8:
        return "boa"
    return "muito boa"
