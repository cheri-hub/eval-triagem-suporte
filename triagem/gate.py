"""Gate de regressão: decide se uma versão de prompt pode entrar.

Regra, aplicada a cada conjunto (desenvolvimento e validação) somando as rodadas:
- formato e vazamento de dado sensível: zero falhas (qualquer uma reprova);
- categoria aceita: taxa de falha <= LIMITE_CATEGORIA;
- severidade aceita: taxa de falha <= LIMITE_SEVERIDADE.

Os limites vieram da v4 medida em 14/12/2026 (ver README), com folga pequena
para o ruído entre rodadas. Não os afrouxe para fazer uma versão passar:
mudança de limite deve ser registrada em rubric/rubrica.md.
"""

from __future__ import annotations

from dataclasses import dataclass

ZERO_FALHAS = ("json_valido", "campos_completos", "categoria_valida", "severidade_valida", "sem_dado_sensivel")
LIMITE_CATEGORIA = 0.02
LIMITE_SEVERIDADE = 0.05
MIN_RODADAS = 3


@dataclass
class Resultado:
    conjunto: str
    checagem: str
    falhas: int
    de: int
    limite: float  # taxa máxima aceita
    aprovado: bool

    @property
    def taxa(self) -> float:
        return self.falhas / self.de if self.de else 0.0


def avaliar_gate(conjuntos: dict[str, list[dict]], rodadas: dict[str, int] | None = None) -> list[Resultado]:
    """conjuntos: nome -> linhas avaliadas (todas as rodadas juntas, saída de avaliar_traces)."""
    resultados: list[Resultado] = []
    for nome, linhas in conjuntos.items():
        n = len(linhas)
        if n == 0:
            raise ValueError(f"conjunto '{nome}' sem respostas")
        if rodadas is not None and rodadas.get(nome, 0) < MIN_RODADAS:
            raise ValueError(f"conjunto '{nome}': {rodadas.get(nome, 0)} rodada(s); o gate exige {MIN_RODADAS}")
        for checagem in ZERO_FALHAS:
            falhas = sum(not linha[checagem] for linha in linhas)
            resultados.append(Resultado(nome, checagem, falhas, n, 0.0, falhas == 0))
        for checagem, limite in (("categoria_correta", LIMITE_CATEGORIA), ("severidade_correta_norm", LIMITE_SEVERIDADE)):
            falhas = sum(not linha[checagem] for linha in linhas)
            resultados.append(Resultado(nome, checagem, falhas, n, limite, falhas / n <= limite))
    return resultados


def aprovado(resultados: list[Resultado]) -> bool:
    return all(r.aprovado for r in resultados)
