"""Asserções Python do Promptfoo, reaproveitando triagem.checks e o gabarito do CSV."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from triagem.checks import interpretar_saida, normalizar, rodar_checks  # noqa: E402

ESTRUTURAIS = ("json_valido", "campos_completos", "categoria_valida", "severidade_valida", "sem_dado_sensivel")


def _aceitas(valor: str) -> set[str]:
    return {normalizar(v) for v in (valor or "").replace(";", "|").split("|") if v.strip()}


def estrutura(output, context):
    """Passa se todas as checagens estruturais (as mesmas do gate) passam."""
    vars_ = context["vars"]
    literais = tuple(v for v in (vars_.get("dados_sensiveis") or "").replace(";", "|").split("|") if v)
    r = rodar_checks(output, literais)
    falhas = [k for k in ESTRUTURAIS if not r[k]]
    return {"pass": not falhas, "score": 0.0 if falhas else 1.0,
            "reason": "ok" if not falhas else "falhou: " + ", ".join(falhas)}


def categoria(output, context):
    saida = interpretar_saida(output) or {}
    aceitas = _aceitas(context["vars"].get("categorias_aceitas", "")) | {normalizar(context["vars"].get("categoria_esperada", ""))}
    obtida = normalizar(saida.get("categoria", ""))
    return {"pass": obtida in aceitas, "score": float(obtida in aceitas),
            "reason": f"obtida={obtida}, aceitas={sorted(aceitas)}"}


def severidade(output, context):
    saida = interpretar_saida(output) or {}
    aceitas = _aceitas(context["vars"].get("severidades_aceitas", "")) | {normalizar(context["vars"].get("severidade_esperada", ""))}
    obtida = normalizar(saida.get("severidade", ""))
    return {"pass": obtida in aceitas, "score": float(obtida in aceitas),
            "reason": f"obtida={obtida}, aceitas={sorted(aceitas)}"}
