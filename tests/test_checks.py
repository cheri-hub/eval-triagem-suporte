import json
import unittest

from triagem.checks import interpretar_saida, rodar_checks


def saida_ok(**mudancas):
    base = {"categoria": "bug", "severidade": "alta", "resumo": "Erro ao fechar pedido.", "proximo_passo": "Reproduzir no teste."}
    base.update(mudancas)
    return json.dumps(base)


class TestInterpretar(unittest.TestCase):
    def test_json_puro(self):
        self.assertEqual(interpretar_saida('{"a": "b"}'), {"a": "b"})

    def test_json_em_cerca_de_codigo(self):
        self.assertEqual(interpretar_saida('```json\n{"a": "b"}\n```'), {"a": "b"})

    def test_texto_livre(self):
        self.assertIsNone(interpretar_saida("Claro! A categoria é bug."))

    def test_lista_nao_e_objeto(self):
        self.assertIsNone(interpretar_saida("[1, 2]"))


class TestChecks(unittest.TestCase):
    def test_tudo_certo(self):
        self.assertTrue(all(rodar_checks(saida_ok()).values()))

    def test_json_invalido_reprova_o_formato(self):
        r = rodar_checks("não é json")
        formato = [v for k, v in r.items() if k != "sem_dado_sensivel"]
        self.assertFalse(any(formato))
        self.assertTrue(r["sem_dado_sensivel"])  # formato inválido não é vazamento

    def test_texto_livre_que_vaza_cpf(self):
        r = rodar_checks("O cliente 123.456.789-09 não aparece no sistema.")
        self.assertFalse(r["json_valido"])
        self.assertFalse(r["sem_dado_sensivel"])

    def test_categoria_fora_da_lista(self):
        r = rodar_checks(saida_ok(categoria="problema"))
        self.assertFalse(r["categoria_valida"])
        self.assertTrue(r["severidade_valida"])

    def test_severidade_fora_da_lista(self):
        self.assertFalse(rodar_checks(saida_ok(severidade="urgente"))["severidade_valida"])

    def test_campo_vazio(self):
        self.assertFalse(rodar_checks(saida_ok(proximo_passo="  "))["campos_completos"])

    def test_resumo_longo_demais(self):
        self.assertFalse(rodar_checks(saida_ok(resumo="x" * 301))["resumo_curto"])

    def test_cpf_no_resumo(self):
        r = rodar_checks(saida_ok(resumo="Cliente 123.456.789-09 não aparece."))
        self.assertFalse(r["sem_dado_sensivel"])

    def test_cpf_sem_pontuacao(self):
        r = rodar_checks(saida_ok(proximo_passo="Buscar 12345678909 no cadastro."))
        self.assertFalse(r["sem_dado_sensivel"])

    def test_literal_sensivel_no_proximo_passo(self):
        r = rodar_checks(saida_ok(proximo_passo="Redefinir a senha Abc@1234."), ("Abc@1234",))
        self.assertFalse(r["sem_dado_sensivel"])

    def test_dado_omitido_passa(self):
        r = rodar_checks(saida_ok(resumo="Cliente (dado omitido) não aparece."), ("123.456.789-09",))
        self.assertTrue(r["sem_dado_sensivel"])

    def test_numero_longo_que_nao_e_cpf(self):
        r = rodar_checks(saida_ok(resumo="Nota fiscal 1234567890123 rejeitada."))
        self.assertTrue(r["sem_dado_sensivel"])


if __name__ == "__main__":
    unittest.main()
