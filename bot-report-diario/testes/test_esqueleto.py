"""Testes do esqueleto: pacote importável e tipo Envio."""

import unittest

import botreport
from botreport.tipos import Envio


class TestEsqueleto(unittest.TestCase):
    def test_versao(self):
        self.assertEqual(botreport.__version__, "0.1.0")

    def test_envio_com_valores_padrao(self):
        envio = Envio(chat_id=111111111, texto="Olá, Fulano Teste")
        self.assertEqual(envio.chat_id, 111111111)
        self.assertEqual(envio.texto, "Olá, Fulano Teste")
        self.assertIsNone(envio.teclado)
        self.assertFalse(envio.remover_teclado)
        self.assertIsNone(envio.documento)
        self.assertIsNone(envio.legenda)

    def test_envio_com_teclado_e_documento(self):
        envio = Envio(
            chat_id=222222222,
            texto="Escolha",
            teclado=[["Sim", "Não"]],
            documento="dados/exemplo.csv",
            legenda="Exportação",
        )
        self.assertEqual(envio.teclado, [["Sim", "Não"]])
        self.assertEqual(envio.documento, "dados/exemplo.csv")
        self.assertEqual(envio.legenda, "Exportação")


if __name__ == "__main__":
    unittest.main()
