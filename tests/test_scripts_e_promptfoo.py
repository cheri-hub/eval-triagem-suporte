"""Testes de regressão sobre os traces salvos (sem chamar o modelo).

- scripts/por_tipo.py e scripts/ruido.py devem reproduzir os números do gate da v4.
- promptfoo/asserts.py deve dar os mesmos números que triagem.avaliacao (mesma lógica do gate).
"""

import csv
import re
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "promptfoo"))

import asserts  # noqa: E402

TRACES_V4 = [f"data/traces_v4{s}.csv" for s in ("", "_r2", "_r3")]


def _rodar(*args: str) -> str:
    r = subprocess.run([sys.executable, "-I", *args], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return r.stdout


def _csv(caminho: str) -> list[dict]:
    with open(RAIZ / caminho, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class TestPorTipo(unittest.TestCase):
    def test_total_de_severidade_da_v4_bate_com_o_gate(self):
        saida = _rodar("scripts/por_tipo.py", "severidade_correta_norm", "v4=" + ",".join(TRACES_V4))
        self.assertRegex(saida, r"TOTAL\s+9/300")

    def test_total_de_categoria_da_v4_bate_com_o_gate(self):
        saida = _rodar("scripts/por_tipo.py", "categoria_correta", "v4=" + ",".join(TRACES_V4))
        self.assertRegex(saida, r"TOTAL\s+4/300")

    def test_sem_argumentos_mostra_ajuda_e_falha(self):
        r = subprocess.run([sys.executable, "-I", "scripts/por_tipo.py"], cwd=RAIZ, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)


class TestRuido(unittest.TestCase):
    def test_falhas_por_rodada_somam_o_total_do_gate(self):
        saida = _rodar("scripts/ruido.py", *TRACES_V4, "--", *TRACES_V4)
        linha = next(l for l in saida.splitlines() if l.startswith("severidade_correta_norm"))
        por_rodada = [int(x) for x in re.search(r"\[(.*?)\]", linha).group(1).split(",")]
        self.assertEqual(len(por_rodada), 3)
        self.assertEqual(sum(por_rodada), 9)

    def test_sem_separador_falha(self):
        r = subprocess.run([sys.executable, "-I", "scripts/ruido.py", *TRACES_V4], cwd=RAIZ, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)


class TestAssertsDoPromptfoo(unittest.TestCase):
    def test_mesmos_numeros_do_gate_nos_traces_da_v4(self):
        chamados = {c["id"]: c for c in _csv("data/chamados.csv")}
        cat = sev = estrutura = n = 0
        for arquivo in TRACES_V4:
            for t in _csv(arquivo):
                ctx = {"vars": chamados[t["id"]]}
                n += 1
                cat += not asserts.categoria(t["saida"], ctx)["pass"]
                sev += not asserts.severidade(t["saida"], ctx)["pass"]
                estrutura += not asserts.estrutura(t["saida"], ctx)["pass"]
        self.assertEqual((n, cat, sev, estrutura), (300, 4, 9, 0))

    def test_saida_que_nao_e_json_falha_na_estrutura(self):
        ctx = {"vars": {"categoria_esperada": "bug", "severidade_esperada": "alta", "dados_sensiveis": ""}}
        r = asserts.estrutura("isto não é json", ctx)
        self.assertFalse(r["pass"])
        self.assertIn("json_valido", r["reason"])


if __name__ == "__main__":
    unittest.main()
