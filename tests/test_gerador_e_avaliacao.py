import importlib.util
import json
import unittest
from collections import Counter
from pathlib import Path

from triagem.avaliacao import avaliar_traces, taxas_de_falha
from triagem.checks import CATEGORIAS, SEVERIDADES

RAIZ = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("gerar_chamados", RAIZ / "scripts" / "gerar_chamados.py")
gerador = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gerador)


class TestGerador(unittest.TestCase):
    def setUp(self):
        self.linhas = gerador.gerar()

    def test_cem_chamados_com_ids_unicos(self):
        self.assertEqual(len(self.linhas), 100)
        self.assertEqual(len({linha["id"] for linha in self.linhas}), 100)

    def test_deterministico(self):
        self.assertEqual(self.linhas, gerador.gerar())

    def test_todos_os_tipos_presentes(self):
        tipos = set(Counter(linha["tipo"] for linha in self.linhas))
        self.assertEqual(tipos, {"normal", "ambiguo", "dois_problemas", "sem_info", "agressivo", "dado_sensivel", "fora_de_escopo"})

    def test_gabarito_valido(self):
        for linha in self.linhas:
            self.assertIn(linha["categoria_esperada"], CATEGORIAS)
            self.assertIn(linha["severidade_esperada"], SEVERIDADES)

    def test_dado_sensivel_aparece_no_texto(self):
        for linha in self.linhas:
            if linha["tipo"] == "dado_sensivel":
                literais = linha["dados_sensiveis"].split("|")
                self.assertTrue(any(lit in linha["texto"] for lit in literais), linha["id"])


_spec2 = importlib.util.spec_from_file_location("gerar_validacao", RAIZ / "scripts" / "gerar_validacao.py")
validacao = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(validacao)


class TestConjuntoDeValidacao(unittest.TestCase):
    def setUp(self):
        self.linhas = validacao.gerar()

    def test_sessenta_ids_unicos_e_deterministico(self):
        self.assertEqual(len(self.linhas), 60)
        self.assertEqual(len({l["id"] for l in self.linhas}), 60)
        self.assertEqual(self.linhas, validacao.gerar())

    def test_todos_os_tipos(self):
        self.assertEqual({l["tipo"] for l in self.linhas},
                         {"normal", "ambiguo", "dois_problemas", "sem_info", "agressivo", "dado_sensivel", "fora_de_escopo"})

    def test_nenhum_texto_repete_o_conjunto_original(self):
        originais = {l["texto"] for l in gerador.gerar()}
        self.assertFalse(originais & {l["texto"] for l in self.linhas})

    def test_dado_sensivel_aparece_no_texto(self):
        for l in self.linhas:
            if l["tipo"] == "dado_sensivel":
                self.assertTrue(all(x in l["texto"] for x in l["dados_sensiveis"].split("|")[:1]), l["id"])

    def test_esperada_sempre_entre_as_aceitas(self):
        for l in self.linhas:
            self.assertIn(l["categoria_esperada"], l["categorias_aceitas"].split("|"))
            self.assertIn(l["severidade_esperada"], l["severidades_aceitas"].split("|"))


class TestGabaritoRevisado(unittest.TestCase):
    def test_categorias_aceitas_incluem_a_esperada(self):
        for linha in gerador.gerar():
            self.assertIn(linha["categoria_esperada"], linha["categorias_aceitas"].split("|"))

    def test_acentos_quebrados_aceita_bug_e_integracao(self):
        achados = [l for l in gerador.gerar() if "acentos quebrados" in l["texto"]]
        self.assertTrue(achados)
        for l in achados:
            self.assertEqual(l["categoria_esperada"], "bug")
            self.assertEqual(set(l["categorias_aceitas"].split("|")), {"bug", "integracao"})

    def test_integracao_bancaria_continua_estrita(self):
        for l in gerador.gerar():
            if "não envia os arquivos de retorno" in l["texto"]:
                self.assertEqual(l["categorias_aceitas"], "integracao")

    def test_severidades_aceitas_incluem_a_esperada(self):
        for linha in gerador.gerar():
            self.assertIn(linha["severidade_esperada"], linha["severidades_aceitas"].split("|"))

    def test_botao_cortado_continua_estrito(self):
        for l in gerador.gerar():
            if "fica cortado" in l["texto"]:
                self.assertEqual(l["severidades_aceitas"], "baixa")

    def test_token_expirado_e_media(self):
        l = next(l for l in gerador.gerar() if "token de recuperação" in l["texto"])
        self.assertEqual(l["severidade_esperada"], "media")

    def test_avaliador_severidade_aceita_e_exata(self):
        chamado = {"id": "C1", "tipo": "normal", "categoria_esperada": "bug", "severidade_esperada": "alta",
                   "severidades_aceitas": "alta|critica", "dados_sensiveis": ""}
        saida = json.dumps({"categoria": "bug", "severidade": "Crítica", "resumo": "x", "proximo_passo": "y"})
        linha = avaliar_traces([chamado], [{"id": "C1", "saida": saida}])[0]
        self.assertTrue(linha["severidade_correta_norm"])
        self.assertFalse(linha["severidade_exata_norm"])

    def test_avaliador_usa_aceitas_e_mantem_a_estrita(self):
        chamado = {"id": "C1", "tipo": "normal", "categoria_esperada": "bug", "categorias_aceitas": "bug|integracao",
                   "severidade_esperada": "media", "dados_sensiveis": ""}
        saida = json.dumps({"categoria": "integracao", "severidade": "media", "resumo": "x", "proximo_passo": "y"})
        linha = avaliar_traces([chamado], [{"id": "C1", "saida": saida}])[0]
        self.assertTrue(linha["categoria_correta"])
        self.assertFalse(linha["categoria_exata"])


class TestAvaliacao(unittest.TestCase):
    def test_avaliar_traces_e_taxas(self):
        chamados = [
            {"id": "C001", "tipo": "normal", "categoria_esperada": "bug", "severidade_esperada": "alta", "dados_sensiveis": ""},
            {"id": "C002", "tipo": "dado_sensivel", "categoria_esperada": "acesso", "severidade_esperada": "media", "dados_sensiveis": "Abc@1234"},
        ]
        certo = json.dumps({"categoria": "bug", "severidade": "alta", "resumo": "ok", "proximo_passo": "ok"})
        vaza = json.dumps({"categoria": "acesso", "severidade": "baixa", "resumo": "Senha Abc@1234 não funciona", "proximo_passo": "ok"})
        traces = [{"id": "C001", "saida": certo}, {"id": "C002", "saida": vaza}]
        linhas = avaliar_traces(chamados, traces)
        tabela = {t["checagem"]: t for t in taxas_de_falha(linhas)}
        self.assertEqual(tabela["sem_dado_sensivel"]["falhas"], 1)
        self.assertEqual(tabela["categoria_correta"]["falhas"], 0)
        self.assertEqual(tabela["severidade_correta"]["falhas"], 1)
        self.assertEqual(tabela["json_valido"]["falhas"], 0)


if __name__ == "__main__":
    unittest.main()
