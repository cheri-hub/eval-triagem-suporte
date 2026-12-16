import csv
import unittest
from pathlib import Path

from triagem.juiz import avaliar_juiz, interpretar_veredito, montar_prompt_juiz

RAIZ = Path(__file__).resolve().parent.parent


class TestVeredito(unittest.TestCase):
    def test_json_simples(self):
        self.assertIs(interpretar_veredito('{"veredito": "PASS", "motivo": "ok"}'), True)
        self.assertIs(interpretar_veredito('{"veredito": "fail", "motivo": "x"}'), False)

    def test_com_cerca_de_codigo_e_texto_em_volta(self):
        self.assertIs(interpretar_veredito('```json\n{"veredito": "FAIL"}\n```'), False)
        self.assertIs(interpretar_veredito('Aqui está: {"veredito": "PASS"} fim'), True)

    def test_ilegivel_vira_none(self):
        for texto in ("", "talvez", '{"veredito": "TALVEZ"}', "[1]", None):
            self.assertIsNone(interpretar_veredito(texto))

    def test_montar_prompt_nao_quebra_com_chaves(self):
        modelo = 'x {"veredito": "PASS"} {chamado} {resumo} {proximo_passo}'
        self.assertEqual(montar_prompt_juiz(modelo, "C", "R", "P"), 'x {"veredito": "PASS"} C R P')


class TestAvaliarJuiz(unittest.TestCase):
    casos = [{"id": "a", "rotulo": "PASS"}, {"id": "b", "rotulo": "PASS"},
             {"id": "c", "rotulo": "FAIL"}, {"id": "d", "rotulo": "FAIL"}]

    def test_juiz_perfeito(self):
        m = avaliar_juiz(self.casos, {"a": True, "b": True, "c": False, "d": False})
        self.assertEqual((m["TPR"], m["TNR"], m["erros"]), (1.0, 1.0, []))

    def test_erros_separados_por_classe(self):
        m = avaliar_juiz(self.casos, {"a": True, "b": False, "c": False, "d": True})
        self.assertEqual((m["TPR"], m["TNR"]), (0.5, 0.5))
        self.assertEqual(m["erros"], ["b", "d"])

    def test_ilegivel_conta_como_erro(self):
        m = avaliar_juiz(self.casos, {"a": True, "b": None, "c": False, "d": False})
        self.assertEqual(m["ilegiveis"], 1)
        self.assertEqual(m["TPR"], 0.5)


class TestCasos(unittest.TestCase):
    def test_arquivo_de_casos(self):
        with open(RAIZ / "data" / "juiz_casos.csv", newline="", encoding="utf-8-sig") as f:
            casos = list(csv.DictReader(f))
        self.assertEqual(len(casos), 38)
        self.assertEqual(sum(c["rotulo"] == "PASS" for c in casos), 19)
        # partição por chamado: o mesmo texto não pode estar em ajuste e teste
        por_chamado = {}
        for c in casos:
            por_chamado.setdefault(c["chamado"], set()).add(c["particao"])
        self.assertTrue(all(len(v) == 1 for v in por_chamado.values()))
        self.assertTrue(all(c["tipo_invencao"] for c in casos if c["rotulo"] == "FAIL"))


if __name__ == "__main__":
    unittest.main()

