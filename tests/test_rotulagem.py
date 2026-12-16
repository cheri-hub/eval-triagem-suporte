import json
import unittest

from triagem.rotulagem import COLUNAS_FOLHA, COTA_POR_TIPO, MODOS, concordancia, montar_amostra, normalizar_rotulo

TIPOS = list(COTA_POR_TIPO)


def cenario():
    chamados = [{"id": f"C{i:03d}", "tipo": TIPOS[i % len(TIPOS)], "texto": f"chamado {i}",
                 "categoria_esperada": "bug", "severidade_esperada": "alta"} for i in range(100)]
    saida = json.dumps({"categoria": "bug", "severidade": "alta", "resumo": "r", "proximo_passo": "p"})
    t1 = [{"id": c["id"], "saida": saida} for c in chamados]
    t2 = [{"id": c["id"], "saida": saida} for c in chamados]
    return chamados, t1, t2


class TestAmostra(unittest.TestCase):
    def test_trinta_itens_com_cotas_e_metade_de_cada_versao(self):
        folha, chave = montar_amostra(*cenario())
        self.assertEqual(len(folha), 30)
        self.assertEqual(len({c["id"] for c in chave}), 30)
        self.assertEqual(sum(c["versao"] == "v1" for c in chave), 15)
        for tipo, cota in COTA_POR_TIPO.items():
            self.assertEqual(sum(c["tipo"] == tipo for c in chave), cota)

    def test_deterministica(self):
        self.assertEqual(montar_amostra(*cenario()), montar_amostra(*cenario()))

    def test_folha_cega(self):
        folha, _ = montar_amostra(*cenario())
        for linha in folha:
            self.assertEqual(list(linha), COLUNAS_FOLHA)
            for chave in ("versao", "tipo", "categoria_esperada", "severidade_esperada", "id"):
                self.assertNotIn(chave, linha)
            self.assertTrue(all(linha[m] == "" for m in MODOS))


class TestConcordancia(unittest.TestCase):
    def linhas(self, valores):
        return [{"item": f"R{i:02d}", **{m: v for m in MODOS}} for i, v in enumerate(valores)]

    def test_concordancia_total(self):
        r = concordancia(self.linhas(["PASS", "FAIL", "PASS", "FAIL"]), self.linhas(["pass", "fail", "pass", "fail"]))
        self.assertEqual(r["cat_ok"]["kappa"], 1.0)
        self.assertEqual(r["cat_ok"]["divergencias"], [])

    def test_divergencia_listada(self):
        r = concordancia(self.linhas(["PASS", "PASS", "FAIL", "FAIL"]), self.linhas(["PASS", "FAIL", "FAIL", "FAIL"]))
        self.assertEqual(r["sev_ok"]["divergencias"], ["R01"])
        self.assertEqual(r["sev_ok"]["concordancia"], 0.75)
        self.assertEqual(r["sev_ok"]["kappa"], 0.5)

    def test_itens_em_branco_sao_ignorados(self):
        r = concordancia(self.linhas(["PASS", ""]), self.linhas(["PASS", "FAIL"]))
        self.assertEqual(r["cat_ok"]["n"], 1)

    def test_sem_dados(self):
        self.assertIsNone(concordancia(self.linhas(["", ""]), self.linhas(["", ""]))["cat_ok"]["kappa"])

    def test_rotulo_invalido(self):
        with self.assertRaises(ValueError):
            normalizar_rotulo("talvez")


if __name__ == "__main__":
    unittest.main()
