import csv
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from triagem import runner
from triagem.avaliacao import avaliar_traces, ler_csv

RAIZ = Path(__file__).resolve().parent.parent
NOVAS = ("tokens_entrada", "tokens_saida", "custo_estimado_usd")
DADO = {"result": "ok", "total_cost_usd": 0.5,
        "usage": {"input_tokens": 2, "cache_creation_input_tokens": 100,
                  "cache_read_input_tokens": 30, "output_tokens": 4}}


def rodar(*extra, modelo="haiku"):
    with tempfile.TemporaryDirectory() as pasta:
        saida = Path(pasta) / "t.csv"
        argv = ["runner", "--prompt", str(RAIZ / "prompts" / "v4.txt"), "--saida", str(saida),
                "--limite", "1", *extra]
        with mock.patch.object(sys, "argv", argv), \
                mock.patch.object(runner, "localizar_claude", return_value="claude"), \
                mock.patch.dict("os.environ", {"TRIAGEM_MODEL": modelo}), \
                mock.patch("builtins.print"):
            runner.main()
        with open(saida, encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))[0]


def litellm_falso(oculto):
    resposta = types.SimpleNamespace(
        choices=[types.SimpleNamespace(message=types.SimpleNamespace(content="ok"))],
        usage=types.SimpleNamespace(prompt_tokens=7, completion_tokens=3),
        _hidden_params=oculto)
    return types.SimpleNamespace(completion=lambda **kw: resposta)


class TestRunnerGravaCusto(unittest.TestCase):
    def test_backend_cli_grava_tokens_e_custo_estimado(self):
        with mock.patch.object(runner, "chamar_cli_dado", return_value=DADO):
            linha = rodar()
        self.assertEqual(linha["saida"], "ok")
        self.assertEqual([linha[c] for c in NOVAS], ["132", "4", "0.5"])

    def test_backend_litellm_grava_tokens_e_custo_estimado(self):
        with mock.patch.dict(sys.modules, {"litellm": litellm_falso({"response_cost": 0.25})}):
            linha = rodar("--backend", "litellm", modelo="x/y")
        self.assertEqual([linha[c] for c in NOVAS], ["7", "3", "0.25"])

    def test_custo_desconhecido_fica_vazio(self):
        with mock.patch.dict(sys.modules, {"litellm": litellm_falso({})}):
            linha = rodar("--backend", "litellm", modelo="x/y")
        self.assertEqual(linha["custo_estimado_usd"], "")

    def test_erro_deixa_as_colunas_vazias(self):
        with mock.patch.object(runner, "chamar_cli_dado", side_effect=RuntimeError("caiu")):
            linha = rodar()
        self.assertTrue(linha["saida"].startswith("ERRO:"))
        self.assertEqual([linha[c] for c in NOVAS], ["", "", ""])


class TestTracesAntigos(unittest.TestCase):
    def test_avaliacao_igual_com_e_sem_as_colunas_novas(self):
        chamados = ler_csv(RAIZ / "data" / "chamados.csv")
        antigos = ler_csv(RAIZ / "data" / "traces_v4.csv")
        self.assertNotIn("custo_estimado_usd", antigos[0])
        novos = [{**t, "tokens_entrada": "1", "tokens_saida": "1", "custo_estimado_usd": "0.1"}
                 for t in antigos]
        self.assertEqual(avaliar_traces(chamados, antigos), avaliar_traces(chamados, novos))


if __name__ == "__main__":
    unittest.main()
