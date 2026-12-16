"""Estatística pequena e legível para as avaliações. Sem dependências."""

from __future__ import annotations

import math


def wilson_interval(falhas: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalo de Wilson de 95% para uma taxa como 8 falhas em 25."""
    if n == 0:
        return (0.0, 0.0)
    p = falhas / n
    denom = 1 + z**2 / n
    centro = (p + z**2 / (2 * n)) / denom
    meia = z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return (max(0.0, centro - meia), min(1.0, centro + meia))


def mcnemar_exato(antes: list[bool], depois: list[bool]) -> dict:
    """Compara duas execuções nas MESMAS perguntas. True = passou.

    Só contam os casos que mudaram: corrigidos (falhou antes, passou depois)
    e quebrados (passou antes, falhou depois). p-valor bilateral exato.
    """
    if len(antes) != len(depois):
        raise ValueError("as duas execuções precisam ter o mesmo tamanho")
    corrigidos = sum((not a) and d for a, d in zip(antes, depois))
    quebrados = sum(a and (not d) for a, d in zip(antes, depois))
    n = corrigidos + quebrados
    if n == 0:
        p = 1.0
    else:
        k = min(corrigidos, quebrados)
        cauda = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
        p = min(1.0, 2 * cauda)
    return {"corrigidos": corrigidos, "quebrados": quebrados, "p_valor": round(p, 4)}


def kappa_cohen(a: list, b: list) -> float:
    """Concordância entre dois avaliadores corrigida pelo acaso (0 = acaso, 1 = perfeita)."""
    if len(a) != len(b) or not a:
        raise ValueError("listas vazias ou de tamanhos diferentes")
    n = len(a)
    observada = sum(x == y for x, y in zip(a, b)) / n
    rotulos = set(a) | set(b)
    esperada = sum((a.count(r) / n) * (b.count(r) / n) for r in rotulos)
    if esperada == 1:
        return 1.0
    return (observada - esperada) / (1 - esperada)


def tpr_tnr(humano: list[bool], juiz: list[bool]) -> dict:
    """PASS (True) é a classe positiva.

    TPR: dos casos que o humano aprovou, quantos o juiz aprovou.
    TNR: dos casos que o humano reprovou, quantos o juiz reprovou.
    """
    if len(humano) != len(juiz):
        raise ValueError("as listas precisam ter o mesmo tamanho")
    pos = [j for h, j in zip(humano, juiz) if h]
    neg = [j for h, j in zip(humano, juiz) if not h]
    tpr = sum(pos) / len(pos) if pos else float("nan")
    tnr = sum(not j for j in neg) / len(neg) if neg else float("nan")
    return {"TPR": round(tpr, 3), "TNR": round(tnr, 3), "humano_pass": len(pos), "humano_fail": len(neg)}


def rogan_gladen(taxa_observada: float, tpr: float, tnr: float) -> float:
    """O juiz diz taxa_observada de PASS. Estima a taxa verdadeira. Exige TPR + TNR > 1."""
    if not (tpr + tnr > 1):  # também pega NaN
        raise ValueError("TPR + TNR precisa ser maior que 1 (juiz melhor que o acaso)")
    return min(1.0, max(0.0, (taxa_observada + tnr - 1) / (tpr + tnr - 1)))
