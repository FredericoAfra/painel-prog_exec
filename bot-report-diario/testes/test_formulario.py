"""Testes do modo formulário (F8, R21). Dados fictícios."""

import unittest

from botreport.campos import carregar_campos
from botreport.formulario import gerar_modelo, interpretar, tem_rotulo


class TestFormulario(unittest.TestCase):
    def setUp(self):
        self.campos = carregar_campos()

    def test_1_basico(self):
        v, n = interpretar("EQUIPE: EQ 05\nPLACA: AAA0A00\nKM INICIAL: 12.345", self.campos)
        self.assertEqual(v, {"equipe": "EQ 05", "placa": "AAA0A00", "km_inicial": "12.345"})
        self.assertEqual(n, "")

    def test_2_minuscula_hifen_acento(self):
        v, n = interpretar("municipio - Belém", self.campos)
        self.assertEqual(v, {"municipio": "Belém"})
        self.assertEqual(n, "")

    def test_3_apelido(self):
        v, _ = interpretar("ENCARREGADA: Fulana Teste", self.campos)
        self.assertEqual(v, {"encarregado": "Fulana Teste"})

    def test_4_multilinha_e_nao_reconhecido(self):
        t = "Bom dia\nCOMPONENTES:\nFulano Teste 000000\nBeltrano Teste 000001\nOBS: chuva"
        v, n = interpretar(t, self.campos)
        self.assertEqual(v["componentes"], "Fulano Teste 000000\nBeltrano Teste 000001")
        self.assertEqual(v["observacoes"], "chuva")
        self.assertEqual(n, "Bom dia")

    def test_5_modelo_devolvido_em_branco(self):
        v, n = interpretar(gerar_modelo(self.campos), self.campos)
        self.assertEqual(set(v), {c.chave for c in self.campos.lista})
        self.assertEqual(len(v), 15)
        self.assertTrue(all(x == "" for x in v.values()))
        self.assertEqual(n, "")

    def test_6_km_texto(self):
        v, _ = interpretar("KM FINAL: doze mil", self.campos)
        self.assertEqual(v, {"km_final": "doze mil"})

    def test_modelo_usa_rotulo_original(self):
        linhas = gerar_modelo(self.campos).split("\n")
        self.assertEqual(linhas[3], "MUNICÍPIO: ")
        self.assertEqual(len(linhas), 15)

    def test_km_inicial_antes_de_km(self):
        v, _ = interpretar("KM INICIAL = 10\nKM FINAL:20", self.campos)
        self.assertEqual(v, {"km_inicial": "10", "km_final": "20"})

    def test_rotulo_repetido_acrescenta(self):
        v, _ = interpretar("OBS: a\nOBS: b", self.campos)
        self.assertEqual(v["observacoes"], "a\nb")

    def test_espaco_antes_do_separador_e_fim_vazio(self):
        v, _ = interpretar("PLACA   : XYZ1A23\nOBS: x\n\n\n", self.campos)
        self.assertEqual(v, {"placa": "XYZ1A23", "observacoes": "x"})

    def test_tem_rotulo(self):
        self.assertTrue(tem_rotulo("oi\nPLACA: 1", self.campos))
        self.assertFalse(tem_rotulo("só conversa", self.campos))
        self.assertFalse(tem_rotulo("", self.campos))

    def test_nada_descartado(self):
        v, n = interpretar("texto solto\nOBS: a\nlinha extra\nPLACA:", self.campos)
        self.assertEqual(n, "texto solto")
        self.assertEqual(v["observacoes"], "a\nlinha extra")
        self.assertEqual(v["placa"], "")


if __name__ == "__main__":
    unittest.main()
