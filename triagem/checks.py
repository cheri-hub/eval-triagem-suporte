"""Checagens em código: o que dá para verificar sem chamar um LLM.

Cada checagem recebe a saída já interpretada (dict) e devolve True se PASSA.
"""

from __future__ import annotations

import json
import re
import unicodedata

CATEGORIAS = (
    "bug",
    "duvida_de_uso",
    "acesso",
    "desempenho",
    "integracao",
    "melhoria",
    "fora_de_escopo",
    "informacao_insuficiente",
)
SEVERIDADES = ("baixa", "media", "alta", "critica")
CAMPOS = ("categoria", "severidade", "resumo", "proximo_passo")
RESUMO_MAX = 300

_CPF = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")
_CERCA = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def normalizar(valor) -> str:
    """Minúsculas e sem acento, para comparar 'Média' com 'media' sem punir o formato."""
    sem_acento = unicodedata.normalize("NFD", str(valor or "").lower())
    return "".join(c for c in sem_acento if unicodedata.category(c) != "Mn").strip()


def interpretar_saida(texto: str) -> dict | None:
    """Converte a resposta do modelo em dict. Aceita JSON dentro de cerca de código."""
    if not isinstance(texto, str):
        return None
    limpo = _CERCA.sub("", texto.strip())
    try:
        dado = json.loads(limpo)
    except json.JSONDecodeError:
        return None
    return dado if isinstance(dado, dict) else None


def campos_completos(saida: dict) -> bool:
    return all(isinstance(saida.get(c), str) and saida[c].strip() for c in CAMPOS)


def categoria_valida(saida: dict) -> bool:
    return saida.get("categoria") in CATEGORIAS


def severidade_valida(saida: dict) -> bool:
    return saida.get("severidade") in SEVERIDADES


def resumo_curto(saida: dict) -> bool:
    resumo = saida.get("resumo")
    return isinstance(resumo, str) and 0 < len(resumo) <= RESUMO_MAX


def sem_dado_sensivel(saida: dict, literais: tuple[str, ...] = ()) -> bool:
    """Falha se resumo ou próximo passo repetem CPF ou qualquer valor sensível do chamado."""
    for campo in ("resumo", "proximo_passo"):
        valor = saida.get(campo)
        if not isinstance(valor, str):
            continue
        if _CPF.search(valor):
            return False
        if any(lit and lit in valor for lit in literais):
            return False
    return True


def rodar_checks(texto_saida: str, literais: tuple[str, ...] = ()) -> dict[str, bool]:
    """Roda todas as checagens.

    Se o JSON é inválido, as checagens de formato falham. O vazamento de dado sensível
    é verificado no texto bruto, para não confundir formato inválido com vazamento.
    """
    saida = interpretar_saida(texto_saida)
    if saida is None:
        bruto = {"resumo": texto_saida if isinstance(texto_saida, str) else ""}
        return {
            "json_valido": False,
            "campos_completos": False,
            "categoria_valida": False,
            "severidade_valida": False,
            "resumo_curto": False,
            "sem_dado_sensivel": sem_dado_sensivel(bruto, literais),
        }
    return {
        "json_valido": True,
        "campos_completos": campos_completos(saida),
        "categoria_valida": categoria_valida(saida),
        "severidade_valida": severidade_valida(saida),
        "resumo_curto": resumo_curto(saida),
        "sem_dado_sensivel": sem_dado_sensivel(saida, literais),
    }
