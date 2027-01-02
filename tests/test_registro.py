import contextlib
import sqlite3
import tempfile
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path

from triagem.registro import LimiteExcedido, Registro


class Modelo:
    """Faz o papel do modelo e conta quantas vezes foi chamado."""

    def __init__(self, custo=0.25, saida="resposta", erro=None, espera=0.0):
        self.chamadas = 0
        self.custo, self.saida, self.erro, self.espera = custo, saida, erro, espera

    def __call__(self):
        self.chamadas += 1
        time.sleep(self.espera)
        if self.erro:
            raise self.erro
        return self.saida, {"tokens_entrada": 10, "tokens_saida": 2, "custo_estimado_usd": self.custo}


class Base(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.banco = Path(pasta.name) / "log.db"
        self.hoje = datetime(2027, 1, 2, 12, 0)

    def registro(self, **kw):
        return Registro(self.banco, agora=lambda: self.hoje, **kw)

    def pedir(self, registro, falso, **troca):
        pedido = {"backend": "cli", "modelo": "haiku", "sistema": "s", "prompt": "p",
                  "chamado_id": "C001", **troca}
        return registro.chamar(funcao=falso, **pedido)

    def log(self, colunas):
        with contextlib.closing(sqlite3.connect(self.banco)) as con:
            return con.execute(f"SELECT {colunas} FROM chamadas ORDER BY id").fetchall()


class TestCache(Base):
    def test_chamada_repetida_nao_vai_ao_modelo(self):
        modelo = Modelo()
        registro = self.registro(usar_cache=True)
        primeira = self.pedir(registro, modelo)
        segunda = self.pedir(registro, modelo)
        self.assertEqual(modelo.chamadas, 1)
        self.assertEqual(segunda[0], primeira[0])
        self.assertEqual(segunda[1], {"tokens_entrada": 0, "tokens_saida": 0, "custo_estimado_usd": 0.0})

    def test_cache_vale_para_outra_execucao_no_mesmo_banco(self):
        modelo = Modelo()
        self.pedir(self.registro(usar_cache=True), modelo)
        self.pedir(self.registro(usar_cache=True), modelo)
        self.assertEqual(modelo.chamadas, 1)

    def test_muda_modelo_prompt_backend_ou_sistema_chama_de_novo(self):
        modelo = Modelo()
        registro = self.registro(usar_cache=True)
        self.pedir(registro, modelo)
        for troca in ({"modelo": "outro"}, {"prompt": "outro chamado"},
                      {"backend": "litellm"}, {"sistema": "outro"}):
            self.pedir(registro, modelo, **troca)
        self.assertEqual(modelo.chamadas, 5)

    def test_sem_cache_ligado_sempre_chama(self):
        modelo = Modelo()
        registro = self.registro()
        self.pedir(registro, modelo)
        self.pedir(registro, modelo)
        self.assertEqual(modelo.chamadas, 2)

    def test_erro_e_resposta_vazia_nao_entram_no_cache(self):
        registro = self.registro(usar_cache=True)
        with self.assertRaises(RuntimeError):
            self.pedir(registro, Modelo(erro=RuntimeError("caiu")))
        self.pedir(registro, Modelo(saida=""))
        depois = Modelo()
        self.pedir(registro, depois)
        self.assertEqual(depois.chamadas, 1)

    def test_iguais_ao_mesmo_tempo_vao_uma_vez_so(self):
        modelo = Modelo(espera=0.05)
        registro = self.registro(usar_cache=True)
        fios = [threading.Thread(target=self.pedir, args=(registro, modelo)) for _ in range(4)]
        for f in fios:
            f.start()
        for f in fios:
            f.join()
        self.assertEqual(modelo.chamadas, 1)


class TestLog(Base):
    def test_cada_chamada_fica_no_log(self):
        registro = self.registro(usar_cache=True, usuario="ana")
        self.pedir(registro, Modelo())
        self.pedir(registro, Modelo())
        with self.assertRaises(RuntimeError):
            self.pedir(registro, Modelo(erro=RuntimeError("caiu")), prompt="q")
        colunas = ("usuario, modelo, chamado_id, tokens_entrada, tokens_saida, "
                   "custo_estimado_usd, cache, situacao")
        self.assertEqual(self.log(colunas), [
            ("ana", "haiku", "C001", 10, 2, 0.25, 0, "ok"),
            ("ana", "haiku", "C001", 0, 0, 0.0, 1, "ok"),
            ("ana", "haiku", "C001", None, None, None, 0, "erro"),
        ])

    def test_log_nao_guarda_o_texto_do_prompt(self):
        self.pedir(self.registro(), Modelo(), prompt="texto-unico-do-chamado")
        self.assertNotIn(b"texto-unico-do-chamado", self.banco.read_bytes())


class TestLimite(Base):
    def test_passou_do_limite_recusa_antes_de_chamar(self):
        registro = self.registro(limite_usd=0.5)
        self.pedir(registro, Modelo())
        self.pedir(registro, Modelo())
        terceiro = Modelo()
        with self.assertRaisesRegex(LimiteExcedido, "limite"):
            self.pedir(registro, terceiro)
        self.assertEqual(terceiro.chamadas, 0)
        self.assertEqual(self.log("situacao")[-1], ("recusada",))

    def test_resposta_do_cache_sai_mesmo_com_o_limite_estourado(self):
        registro = self.registro(limite_usd=0.25, usar_cache=True)
        self.pedir(registro, Modelo())
        self.assertEqual(self.pedir(registro, Modelo())[0], "resposta")

    def test_limite_e_por_usuario(self):
        self.pedir(self.registro(limite_usd=0.25, usuario="ana"), Modelo())
        outro = Modelo()
        self.pedir(self.registro(limite_usd=0.25, usuario="bia"), outro)
        self.assertEqual(outro.chamadas, 1)

    def test_limite_zera_no_dia_seguinte(self):
        registro = self.registro(limite_usd=0.25)
        self.pedir(registro, Modelo())
        self.hoje = datetime(2027, 1, 3, 0, 1)
        modelo = Modelo()
        self.pedir(registro, modelo)
        self.assertEqual(modelo.chamadas, 1)

    def test_com_limite_custo_desconhecido_bloqueia_a_proxima(self):
        registro = self.registro(limite_usd=10)
        self.pedir(registro, Modelo(custo=""))
        seguinte = Modelo()
        with self.assertRaisesRegex(LimiteExcedido, "desconhecido"):
            self.pedir(registro, seguinte)
        self.assertEqual(seguinte.chamadas, 0)

    def test_sem_limite_custo_desconhecido_nao_bloqueia(self):
        registro = self.registro()
        self.pedir(registro, Modelo(custo=""))
        seguinte = Modelo()
        self.pedir(registro, seguinte)
        self.assertEqual(seguinte.chamadas, 1)


if __name__ == "__main__":
    unittest.main()
