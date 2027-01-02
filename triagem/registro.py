"""Cache exato, log de uso e limite de custo por usuário, em um arquivo SQLite (só biblioteca padrão).

`Registro.chamar` envolve uma chamada ao modelo:

1. com o cache ligado, um pedido idêntico (backend, modelo, prompt de sistema e prompt, que já
   contém o chamado) é respondido pelo banco, sem ir ao modelo e sem custo;
2. senão, se o usuário já gastou o limite do dia, a chamada é recusada antes de ir ao modelo;
3. senão, o modelo é chamado. Toda chamada, inclusive a recusada e a que falha, vai para o log.

O limite compara o que já foi gasto, porque o custo de uma chamada só se sabe depois. Por isso a
última chamada aceita pode passar do limite, e com várias em paralelo passam todas as que já
tinham começado. Os custos são estimativas a preço de lista, não fatura.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS chamadas (
    id INTEGER PRIMARY KEY, quando TEXT NOT NULL, usuario TEXT NOT NULL, backend TEXT NOT NULL,
    modelo TEXT NOT NULL, chave TEXT NOT NULL, chamado_id TEXT NOT NULL,
    tokens_entrada INTEGER, tokens_saida INTEGER, custo_estimado_usd REAL,
    cache INTEGER NOT NULL, situacao TEXT NOT NULL,
    rota TEXT NOT NULL DEFAULT 'principal', tentativa INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS cache (chave TEXT PRIMARY KEY, saida TEXT NOT NULL);
"""
SEM_USO = {"tokens_entrada": "", "tokens_saida": "", "custo_estimado_usd": ""}


# colunas que bancos criados antes do roteamento não têm
NOVAS = {"rota": "TEXT NOT NULL DEFAULT 'principal'", "tentativa": "INTEGER NOT NULL DEFAULT 1"}


class LimiteExcedido(Exception):
    pass


class RespostaInvalida(Exception):
    """O modelo respondeu, mas o texto não serve."""

    def __init__(self, saida: str, uso: dict):
        super().__init__("resposta do modelo fora do formato")
        self.saida, self.uso = saida, uso


def conferir(saida: str, uso: dict, validar) -> None:
    if validar and not validar(saida):
        raise RespostaInvalida(saida, uso)


def chave(backend: str, modelo: str, sistema: str, prompt: str) -> str:
    """Muda se qualquer parte do pedido mudar. Um apelido de modelo (como `haiku`) não muda a
    chave quando passa a apontar para outra versão: com cache, use o nome completo."""
    pedido = json.dumps([backend, modelo, sistema, prompt])
    return hashlib.sha256(pedido.encode("utf-8")).hexdigest()


class Registro:
    def __init__(self, banco, usuario: str = "local", limite_usd: float | None = None,
                 usar_cache: bool = False, agora=datetime.now):
        self.banco = Path(banco)
        self.usuario, self.limite_usd, self.usar_cache = usuario, limite_usd, usar_cache
        self.agora = agora
        self._travas: dict[str, threading.Lock] = {}
        self.banco.parent.mkdir(parents=True, exist_ok=True)
        with self._conectar() as con:
            con.executescript(ESQUEMA)
            existentes = {c[1] for c in con.execute("PRAGMA table_info(chamadas)")}
            for coluna, tipo in NOVAS.items():
                if coluna not in existentes:
                    con.execute(f"ALTER TABLE chamadas ADD COLUMN {coluna} {tipo}")

    @contextlib.contextmanager
    def _conectar(self):
        con = sqlite3.connect(self.banco, timeout=30)
        try:
            with con:  # confirma ou desfaz a transação
                yield con
        finally:
            con.close()

    def chamar(self, backend: str, modelo: str, sistema: str, prompt: str, chamado_id: str, funcao,
               rota: str = "principal", tentativa: int = 1, validar=None):
        """`funcao()` chama o modelo e devolve (texto, colunas de uso). Mesmo retorno aqui.
        Com `validar`, resposta reprovada vai para o log e levanta RespostaInvalida."""
        k = chave(backend, modelo, sistema, prompt)
        pedido = (backend, modelo, k, chamado_id, rota, tentativa)
        if not self.usar_cache:
            return self._ir_ao_modelo(pedido, funcao, validar)
        # pedidos iguais em paralelo esperam o primeiro e saem do cache
        with self._travas.setdefault(k, threading.Lock()):
            with self._conectar() as con:
                achado = con.execute("SELECT saida FROM cache WHERE chave = ?", (k,)).fetchone()
            if achado and (not validar or validar(achado[0])):
                uso = {"tokens_entrada": 0, "tokens_saida": 0, "custo_estimado_usd": 0.0}
                self._anotar(pedido, uso, "ok", cache=True)
                return achado[0], uso
            saida, uso = self._ir_ao_modelo(pedido, funcao, validar)
            if saida:
                with self._conectar() as con:
                    con.execute("INSERT OR REPLACE INTO cache VALUES (?, ?)", (k, saida))
            return saida, uso

    def _ir_ao_modelo(self, pedido, funcao, validar):
        self._conferir_limite(pedido)
        try:
            saida, uso = funcao()
        except Exception:
            self._anotar(pedido, SEM_USO, "erro")
            raise
        try:
            conferir(saida, uso, validar)
        except RespostaInvalida:
            self._anotar(pedido, uso, "invalida")  # foi paga: conta no gasto
            raise
        self._anotar(pedido, uso, "ok")
        return saida, uso

    def _conferir_limite(self, pedido) -> None:
        if self.limite_usd is None:
            return
        with self._conectar() as con:
            gasto, sem_custo = con.execute(
                "SELECT COALESCE(SUM(custo_estimado_usd), 0), "
                "COALESCE(SUM(situacao IN ('ok', 'invalida') AND custo_estimado_usd IS NULL), 0) "
                "FROM chamadas WHERE usuario = ? AND substr(quando, 1, 10) = ?",
                (self.usuario, self.agora().date().isoformat())).fetchone()
        if sem_custo:
            motivo = (f"limite de custo: há chamada de hoje com custo desconhecido para "
                      f"'{self.usuario}', então o gasto não pode ser conferido")
        elif gasto >= self.limite_usd:
            motivo = (f"limite de custo atingido para '{self.usuario}': "
                      f"US$ {gasto:.4f} de US$ {self.limite_usd:.4f} hoje")
        else:
            return
        self._anotar(pedido, SEM_USO, "recusada")
        raise LimiteExcedido(motivo)

    def _anotar(self, pedido, uso: dict, situacao: str, cache: bool = False) -> None:
        backend, modelo, k, chamado_id, rota, tentativa = pedido
        medidas = [None if uso[c] == "" else uso[c] for c in SEM_USO]
        with self._conectar() as con:
            con.execute(
                "INSERT INTO chamadas (quando, usuario, backend, modelo, chave, chamado_id, "
                "tokens_entrada, tokens_saida, custo_estimado_usd, cache, situacao, rota, tentativa) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (self.agora().isoformat(), self.usuario, backend, modelo, k, chamado_id,
                 *medidas, int(cache), situacao, rota, tentativa))
