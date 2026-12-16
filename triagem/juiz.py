"""Juiz de LLM para o modo de falha "inventa informação".

PASS (True) = a resposta não inventa. É a classe positiva em tpr_tnr:
TPR = dos casos sem invenção, quantos o juiz aprovou; TNR = dos casos com invenção, quantos reprovou.
"""

from __future__ import annotations

import json
import re

from .stats import tpr_tnr, wilson_interval


def montar_prompt_juiz(modelo: str, chamado: str, resumo: str, proximo_passo: str) -> str:
    return (modelo.replace("{chamado}", chamado).replace("{resumo}", resumo)
            .replace("{proximo_passo}", proximo_passo))


def interpretar_veredito(texto: str) -> bool | None:
    """True = PASS, False = FAIL, None = resposta do juiz ilegível (conta como erro do juiz, não como FAIL)."""
    limpo = re.sub(r"^```(?:json)?\s*|\s*```$", "", (texto or "").strip())
    try:
        dado = json.loads(limpo)
    except json.JSONDecodeError:
        achado = re.search(r"\{.*\}", limpo, re.DOTALL)
        if not achado:
            return None
        try:
            dado = json.loads(achado.group(0))
        except json.JSONDecodeError:
            return None
    if not isinstance(dado, dict):
        return None
    veredito = str(dado.get("veredito", "")).strip().upper()
    return {"PASS": True, "FAIL": False}.get(veredito)


def avaliar_juiz(casos: list[dict], vereditos: dict[str, bool | None]) -> dict:
    """casos: linhas com id e rotulo (PASS/FAIL humano). vereditos: id -> True/False/None.

    Veredito ilegível é contado à parte e, para TPR/TNR, tratado como acerto errado
    (PASS humano lido como FAIL, FAIL humano lido como PASS): é a leitura pessimista.
    """
    humano, juiz, ilegiveis, erros = [], [], 0, []
    for c in casos:
        v = vereditos.get(c["id"])
        esperado = c["rotulo"] == "PASS"
        if v is None:
            ilegiveis += 1
            v = not esperado
        humano.append(esperado)
        juiz.append(v)
        if v != esperado:
            erros.append(c["id"])
    m = tpr_tnr(humano, juiz)
    acertos_pos = round(m["TPR"] * m["humano_pass"])
    acertos_neg = round(m["TNR"] * m["humano_fail"])
    m["TPR_ic95"] = tuple(round(x, 2) for x in wilson_interval(acertos_pos, m["humano_pass"]))
    m["TNR_ic95"] = tuple(round(x, 2) for x in wilson_interval(acertos_neg, m["humano_fail"]))
    m["ilegiveis"] = ilegiveis
    m["erros"] = erros
    return m
