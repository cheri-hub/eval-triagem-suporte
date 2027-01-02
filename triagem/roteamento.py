"""Retry na rota principal e fallback para uma rota reserva (só biblioteca padrão).

Falha é exceção da chamada (erro ou tempo estourado) ou resposta que não é um JSON de triagem.
Recusa por limite de custo não é falha: ela encerra o pedido na hora.

Com as duas rotas no mesmo provedor, isso exercita o roteamento, mas não protege contra a queda
do provedor.
"""

from __future__ import annotations

import subprocess

from .checks import campos_completos, interpretar_saida
from .registro import LimiteExcedido, RespostaInvalida


def resposta_de_triagem(texto: str) -> bool:
    """JSON com os campos preenchidos. Categoria ou severidade fora da lista é erro do modelo,
    que o gate conta; não é motivo para trocar de rota."""
    dado = interpretar_saida(texto)
    return dado is not None and campos_completos(dado)


def descrever(erro: Exception) -> str:
    """Texto do erro para o trace. O do tempo estourado traria o comando, com caminhos da máquina."""
    if isinstance(erro, subprocess.TimeoutExpired):
        return f"tempo de {erro.timeout:g} s estourado"
    return str(erro)


def somar(usos: list[dict]) -> dict:
    """Soma o uso das chamadas que responderam; um valor desconhecido deixa a coluna vazia."""
    return {c: "" if any(u[c] == "" for u in usos) else sum(u[c] for u in usos) for c in usos[0]}


def rotear(rotas, chamar):
    """`rotas`: (nome, modelo, tentativas), em ordem. `chamar(nome, modelo, tentativa)` devolve
    (texto, uso) ou levanta exceção. Devolve (texto, uso somado, modelo que respondeu)."""
    usos, invalida, erro, tentativa = [], None, None, 0
    for nome, modelo, tentativas in rotas:
        for _ in range(tentativas):
            tentativa += 1
            try:
                saida, uso = chamar(nome, modelo, tentativa)
            except LimiteExcedido:
                raise
            except RespostaInvalida as e:
                usos.append(e.uso)
                invalida = (e.saida, modelo)
            except Exception as e:
                erro = e
            else:
                return saida, somar([*usos, uso]), modelo
    if invalida:  # ninguém acertou: o trace guarda o que o modelo disse, para o gate contar
        return invalida[0], somar(usos), invalida[1]
    raise RuntimeError(f"as {tentativa} tentativas falharam; última: {descrever(erro)}")
