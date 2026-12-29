import importlib.util
import json
import subprocess
import unittest
from unittest import mock

from triagem import provedor_litellm, runner

DADO = {"is_error": False, "result": "ok", "total_cost_usd": 0.5,
        "usage": {"input_tokens": 2, "cache_creation_input_tokens": 100,
                  "cache_read_input_tokens": 30, "output_tokens": 4}}


def processo(dado, codigo=0):
    return subprocess.CompletedProcess([], codigo, stdout=json.dumps(dado), stderr="")


class TestCli(unittest.TestCase):
    def test_uso_soma_os_tokens_de_cache_na_entrada(self):
        self.assertEqual(provedor_litellm.uso_do_cli(DADO), (132, 4))

    def test_uso_ausente_vira_zero(self):
        self.assertEqual(provedor_litellm.uso_do_cli({}), (0, 0))

    def test_chamar_cli_dado_devolve_o_json_e_passa_o_sistema(self):
        with mock.patch.object(runner.subprocess, "run", return_value=processo(DADO)) as run:
            dado = runner.chamar_cli_dado("oi", "m", "claude", sistema="S")
        self.assertEqual(dado["total_cost_usd"], 0.5)
        comando = run.call_args.args[0]
        self.assertEqual(comando[comando.index("--system-prompt") + 1], "S")

    def test_erro_do_cli_vira_excecao(self):
        ruim = {"is_error": True, "result": "modelo inexistente"}
        with mock.patch.object(runner.subprocess, "run", return_value=processo(ruim, 1)):
            with self.assertRaisesRegex(RuntimeError, "modelo inexistente"):
                runner.chamar_cli("oi", "m", "claude")


@unittest.skipUnless(importlib.util.find_spec("litellm"), "litellm não instalado (dependência opcional)")
class TestProvedor(unittest.TestCase):
    def setUp(self):
        provedor_litellm.registrar()

    def chamar(self, **extra):
        import litellm

        with mock.patch.object(provedor_litellm, "localizar_claude", return_value="claude"):
            return litellm.completion(model="claude-cli/m", num_retries=0,
                                      messages=[{"role": "user", "content": "oi"}], **extra)

    def test_resposta_tem_texto_tokens_e_custo(self):
        with mock.patch.object(provedor_litellm, "chamar_cli_dado", return_value=DADO) as cli:
            r = self.chamar()
        self.assertEqual(r.choices[0].message.content, "ok")
        self.assertEqual((r.usage.prompt_tokens, r.usage.completion_tokens), (132, 4))
        self.assertEqual(r._hidden_params["custo_cli_usd"], 0.5)
        self.assertEqual(cli.call_args.args[:2], ("oi", "m"))

    def test_timeout_vira_excecao_do_litellm(self):
        import litellm

        estouro = subprocess.TimeoutExpired("claude", 1)
        with mock.patch.object(provedor_litellm, "chamar_cli_dado", side_effect=estouro):
            with self.assertRaises(litellm.Timeout):
                self.chamar(timeout=1)


if __name__ == "__main__":
    unittest.main()
