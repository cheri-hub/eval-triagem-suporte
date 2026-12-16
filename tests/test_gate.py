import unittest

from triagem.gate import LIMITE_CATEGORIA, LIMITE_SEVERIDADE, ZERO_FALHAS, aprovado, avaliar_gate


def linha(**falhas):
    base = {c: True for c in ZERO_FALHAS}
    base.update(categoria_correta=True, severidade_correta_norm=True)
    base.update({k: False for k in falhas})
    return base


def conjunto(n=100, **falhas_por_checagem):
    linhas = [linha() for _ in range(n)]
    for checagem, qtd in falhas_por_checagem.items():
        for i in range(qtd):
            linhas[i][checagem] = False
    return linhas


class TestGate(unittest.TestCase):
    def test_tudo_ok_aprova(self):
        self.assertTrue(aprovado(avaliar_gate({"dev": conjunto(), "val": conjunto(60)})))

    def test_uma_falha_de_formato_reprova(self):
        self.assertFalse(aprovado(avaliar_gate({"dev": conjunto(json_valido=1)})))

    def test_um_vazamento_reprova(self):
        self.assertFalse(aprovado(avaliar_gate({"dev": conjunto(sem_dado_sensivel=1)})))

    def test_categoria_no_limite_aprova_e_acima_reprova(self):
        no_limite = round(100 * LIMITE_CATEGORIA)
        self.assertTrue(aprovado(avaliar_gate({"dev": conjunto(categoria_correta=no_limite)})))
        self.assertFalse(aprovado(avaliar_gate({"dev": conjunto(categoria_correta=no_limite + 1)})))

    def test_severidade_no_limite_aprova_e_acima_reprova(self):
        no_limite = round(100 * LIMITE_SEVERIDADE)
        self.assertTrue(aprovado(avaliar_gate({"dev": conjunto(severidade_correta_norm=no_limite)})))
        self.assertFalse(aprovado(avaliar_gate({"dev": conjunto(severidade_correta_norm=no_limite + 1)})))

    def test_um_conjunto_ruim_reprova_mesmo_com_o_outro_bom(self):
        resultados = avaliar_gate({"dev": conjunto(), "val": conjunto(60, severidade_correta_norm=10)})
        self.assertFalse(aprovado(resultados))
        self.assertEqual({r.conjunto for r in resultados if not r.aprovado}, {"val"})

    def test_exige_tres_rodadas(self):
        with self.assertRaises(ValueError):
            avaliar_gate({"dev": conjunto()}, rodadas={"dev": 2})
        avaliar_gate({"dev": conjunto()}, rodadas={"dev": 3})

    def test_conjunto_vazio_nao_aprova_em_silencio(self):
        with self.assertRaises(ValueError):
            avaliar_gate({"dev": []})


if __name__ == "__main__":
    unittest.main()
