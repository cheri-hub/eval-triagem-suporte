"""Roteamento com falhas injetadas no modelo (sem chamar modelo de verdade)."""

import contextlib
import csv
import io
import json
import sqlite3
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from triagem import runner

RAIZ = Path(__file__).resolve().parent.parent
BOA = json.dumps({"categoria": "bug", "severidade": "alta", "resumo": "r", "proximo_passo": "p"})
FORTE = "claude-sonnet-5-6"
FRACO = "claude-haiku-5-5"


def dado(texto=BOA, custo=0.25):
    return {"result": texto, "total_cost_usd": custo, "usage": {"input_tokens": 10, "output_tokens": 2}}


class Falso:
    """No lugar de chamar_cli_dado: cada modelo segue o seu roteiro; o último passo se repete."""

    def __init__(self, **roteiros):
        self.roteiros = {"fraco": [dado()], "forte": [dado()], **roteiros}
        self.chamadas, self.tempos = [], []

    def __call__(self, prompt, modelo, binario, tempo_limite=180, sistema=""):
        nome = "forte" if modelo == FORTE else "fraco"
        self.chamadas.append(nome)
        self.tempos.append(tempo_limite)
        roteiro = self.roteiros[nome]
        passo = roteiro.pop(0) if len(roteiro) > 1 else roteiro[0]
        if isinstance(passo, Exception):
            raise passo
        return passo


FALHA = RuntimeError("provedor caiu")
DEMORA = subprocess.TimeoutExpired("claude", 60)
LIXO = dado("desculpe, não entendi", custo=0.5)


class Base(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        self.banco = str(self.pasta / "log.db")

    def rodar(self, falso, *extra, reserva=True):
        saida = self.pasta / "t.csv"
        argv = ["runner", "--prompt", str(RAIZ / "prompts" / "v4.txt"), "--saida", str(saida),
                "--limite", "1", *(["--reserva", FORTE] if reserva else []), *extra]
        with mock.patch.object(sys, "argv", argv), \
                mock.patch.object(runner, "localizar_claude", return_value="claude"), \
                mock.patch.object(runner, "chamar_cli_dado", falso), \
                mock.patch.dict("os.environ", {"TRIAGEM_MODEL": FRACO}), \
                mock.patch("builtins.print"):
            runner.main()
        with open(saida, encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))[0]

    def log(self):
        with contextlib.closing(sqlite3.connect(self.banco)) as con:
            return con.execute("SELECT rota, modelo, tentativa, situacao, cache FROM chamadas "
                               "ORDER BY id").fetchall()


class TestRetryEFallback(Base):
    def test_falha_na_principal_repete_e_a_reserva_responde(self):
        falso = Falso(fraco=[FALHA])
        linha = self.rodar(falso, "--banco", self.banco)
        self.assertEqual(falso.chamadas, ["fraco", "fraco", "forte"])
        self.assertEqual((linha["saida"], linha["modelo"]), (BOA, FORTE))
        self.assertEqual(self.log(), [
            ("principal", FRACO, 1, "erro", 0),
            ("principal", FRACO, 2, "erro", 0),
            ("reserva", FORTE, 3, "ok", 0)])

    def test_tempo_estourado_tambem_aciona_a_reserva(self):
        falso = Falso(fraco=[DEMORA])
        self.assertEqual(self.rodar(falso)["modelo"], FORTE)
        self.assertEqual(falso.tempos, [60, 60, 60])

    def test_repeticao_que_da_certo_nao_usa_a_reserva(self):
        falso = Falso(fraco=[FALHA, dado()])
        linha = self.rodar(falso)
        self.assertEqual(falso.chamadas, ["fraco", "fraco"])
        self.assertEqual(linha["modelo"], FRACO)

    def test_lixo_conta_como_falha_e_o_custo_dele_entra(self):
        falso = Falso(fraco=[LIXO])
        linha = self.rodar(falso, "--banco", self.banco)
        self.assertEqual(linha["saida"], BOA)
        self.assertEqual(linha["custo_estimado_usd"], "1.25")
        self.assertEqual([l[3] for l in self.log()], ["invalida", "invalida", "ok"])

    def test_tudo_lixo_o_trace_guarda_a_resposta_do_modelo(self):
        linha = self.rodar(Falso(fraco=[LIXO], forte=[LIXO]))
        self.assertEqual(linha["saida"], "desculpe, não entendi")

    def test_tudo_falhando_vira_erro_no_trace(self):
        falso = Falso(fraco=[FALHA], forte=[FALHA])
        linha = self.rodar(falso)
        self.assertRegex(linha["saida"], "^ERRO: .*provedor caiu")
        self.assertEqual(len(falso.chamadas), 3)

    def test_tempo_estourado_nao_grava_o_comando_no_trace(self):
        demora = subprocess.TimeoutExpired([r"C:\Users\alguem\claude.exe", "-p"], 60)
        for reserva in (True, False):
            saida = self.rodar(Falso(fraco=[demora], forte=[demora]), reserva=reserva)["saida"]
            self.assertIn("tempo de 60 s estourado", saida)
            self.assertNotIn("alguem", saida)

    def test_repeticoes_e_tempo_mudam_por_opcao(self):
        falso = Falso(fraco=[FALHA])
        self.rodar(falso, "--repeticoes", "2", "--tempo-limite", "5")
        self.assertEqual(falso.chamadas, ["fraco"] * 3 + ["forte"])
        self.assertEqual(set(falso.tempos), {5})

    def test_sem_reserva_nada_muda(self):
        falso = Falso(fraco=[LIXO])
        linha = self.rodar(falso, reserva=False)
        self.assertEqual(falso.chamadas, ["fraco"])
        self.assertEqual(falso.tempos, [180])
        self.assertEqual(linha["saida"], "desculpe, não entendi")

    def test_repeticoes_sem_reserva_e_erro_de_uso(self):
        erros = io.StringIO()
        with mock.patch.object(sys, "stderr", erros), self.assertRaises(SystemExit):
            self.rodar(Falso(), "--repeticoes", "2", reserva=False)
        self.assertIn("precisa de --reserva", erros.getvalue())


class TestCacheELimiteNasRotas(Base):
    def test_cache_nao_mistura_respostas_de_modelos_diferentes(self):
        self.rodar(Falso(fraco=[FALHA]), "--banco", self.banco, "--cache")  # só a reserva respondeu
        falso = Falso()
        linha = self.rodar(falso, "--banco", self.banco, "--cache")
        self.assertEqual(falso.chamadas, ["fraco"])  # a principal não usa o cache da reserva
        self.assertEqual(linha["modelo"], FRACO)

    def test_cache_da_reserva_atende_quando_a_principal_falha(self):
        self.rodar(Falso(fraco=[FALHA]), "--banco", self.banco, "--cache")
        falso = Falso(fraco=[FALHA])
        linha = self.rodar(falso, "--banco", self.banco, "--cache")
        self.assertEqual(falso.chamadas, ["fraco", "fraco"])
        self.assertEqual(linha["modelo"], FORTE)
        self.assertEqual(self.log()[-1], ("reserva", FORTE, 3, "ok", 1))

    def test_lixo_guardado_por_uma_execucao_sem_reserva_nao_e_servido(self):
        self.rodar(Falso(fraco=[LIXO]), "--banco", self.banco, "--cache", reserva=False)
        falso = Falso()
        self.assertEqual(self.rodar(falso, "--banco", self.banco, "--cache")["saida"], BOA)
        self.assertEqual(falso.chamadas, ["fraco"])

    def test_limite_vale_na_reserva(self):
        falso = Falso(fraco=[LIXO])
        linha = self.rodar(falso, "--banco", self.banco, "--limite-custo", "1")
        self.assertEqual(falso.chamadas, ["fraco", "fraco"])  # gastou 1,00: a reserva é recusada
        self.assertRegex(linha["saida"], "^ERRO: limite")
        self.assertEqual(self.log()[-1], ("reserva", FORTE, 3, "recusada", 0))

    def test_limite_recusa_na_principal_sem_insistir(self):
        falso = Falso()
        self.rodar(falso, "--banco", self.banco, "--limite-custo", "0")
        self.assertEqual(falso.chamadas, [])
        self.assertEqual(len(self.log()), 1)

    def test_banco_criado_antes_do_roteamento_continua_valendo(self):
        with contextlib.closing(sqlite3.connect(self.banco)) as con, con:
            con.execute("CREATE TABLE chamadas (id INTEGER PRIMARY KEY, quando TEXT NOT NULL, "
                        "usuario TEXT NOT NULL, backend TEXT NOT NULL, modelo TEXT NOT NULL, "
                        "chave TEXT NOT NULL, chamado_id TEXT NOT NULL, tokens_entrada INTEGER, "
                        "tokens_saida INTEGER, custo_estimado_usd REAL, cache INTEGER NOT NULL, "
                        "situacao TEXT NOT NULL)")
        self.rodar(Falso(), "--banco", self.banco)
        self.assertEqual(self.log(), [("principal", FRACO, 1, "ok", 0)])


class TestBackendLitellm(Base):
    def test_sem_repeticao_escondida_do_litellm_e_com_tempo_limite(self):
        pedidos = []

        def completion(**kw):
            pedidos.append((kw["model"], kw["num_retries"], kw.get("timeout")))
            if kw["model"] != "x/forte":
                raise RuntimeError("caiu")
            return types.SimpleNamespace(
                choices=[types.SimpleNamespace(message=types.SimpleNamespace(content=BOA))],
                usage=types.SimpleNamespace(prompt_tokens=1, completion_tokens=1),
                _hidden_params={"response_cost": 0.1})

        with mock.patch.dict(sys.modules, {"litellm": types.SimpleNamespace(completion=completion)}), \
                mock.patch.dict("os.environ", {"TRIAGEM_MODEL": "x/fraco"}):
            saida = self.pasta / "l.csv"
            argv = ["runner", "--prompt", str(RAIZ / "prompts" / "v4.txt"), "--saida", str(saida),
                    "--limite", "1", "--backend", "litellm", "--reserva", "x/forte"]
            with mock.patch.object(sys, "argv", argv), mock.patch("builtins.print"):
                runner.main()
        self.assertEqual(pedidos, [("x/fraco", 0, 60), ("x/fraco", 0, 60), ("x/forte", 0, 60)])


if __name__ == "__main__":
    unittest.main()
