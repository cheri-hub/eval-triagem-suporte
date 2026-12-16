import unittest

from triagem.stats import kappa_cohen, mcnemar_exato, rogan_gladen, tpr_tnr, wilson_interval


class TestWilson(unittest.TestCase):
    def test_sem_amostra(self):
        self.assertEqual(wilson_interval(0, 0), (0.0, 0.0))

    def test_oito_em_vinte_e_cinco(self):
        baixo, alto = wilson_interval(8, 25)
        self.assertAlmostEqual(baixo, 0.172, places=2)
        self.assertAlmostEqual(alto, 0.516, places=2)

    def test_limites_dentro_de_zero_e_um(self):
        baixo, alto = wilson_interval(0, 10)
        self.assertGreaterEqual(baixo, 0.0)
        self.assertLessEqual(alto, 1.0)


class TestMcNemar(unittest.TestCase):
    def test_oito_corrigidos_dois_quebrados(self):
        antes = [False] * 8 + [True] * 2 + [True] * 5
        depois = [True] * 8 + [False] * 2 + [True] * 5
        r = mcnemar_exato(antes, depois)
        self.assertEqual((r["corrigidos"], r["quebrados"]), (8, 2))
        self.assertAlmostEqual(r["p_valor"], 0.1094, places=4)

    def test_sem_mudancas(self):
        self.assertEqual(mcnemar_exato([True, False], [True, False])["p_valor"], 1.0)

    def test_tamanhos_diferentes(self):
        with self.assertRaises(ValueError):
            mcnemar_exato([True], [True, False])


class TestKappa(unittest.TestCase):
    def test_concordancia_parcial(self):
        self.assertAlmostEqual(kappa_cohen([1, 1, 0, 0], [1, 0, 0, 0]), 0.5)

    def test_concordancia_total(self):
        self.assertAlmostEqual(kappa_cohen([1, 0, 1, 0], [1, 0, 1, 0]), 1.0)


class TestJuiz(unittest.TestCase):
    def test_tpr_tnr(self):
        r = tpr_tnr([True, True, False, False], [True, False, False, False])
        self.assertEqual((r["TPR"], r["TNR"]), (0.5, 1.0))

    def test_rogan_gladen(self):
        self.assertAlmostEqual(rogan_gladen(0.5, 0.9, 0.9), 0.5)
        self.assertAlmostEqual(rogan_gladen(0.6, 0.9, 0.8), 0.5714, places=3)

    def test_juiz_pior_que_o_acaso(self):
        with self.assertRaises(ValueError):
            rogan_gladen(0.5, 0.4, 0.5)


if __name__ == "__main__":
    unittest.main()
