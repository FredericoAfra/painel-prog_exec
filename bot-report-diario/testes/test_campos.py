"""Testes do carregador de campos (F8, R21, D22). Sem rede e sem pacotes externos."""

import json
import os
import tempfile
import unittest

from botreport.campos import CAMINHO_PADRAO, ErroCampos, carregar_campos, normalizar

ORDEM_ROTULOS = [
    "EQUIPE", "SETOR", "ENCARREGADO(A)", "MUNICÍPIO", "LOCALIDADE", "NOTA",
    "COMPONENTES", "CLIENTE", "PLACA", "KM INICIAL", "KM FINAL", "HORA INICIAL",
    "HORA FINAL", "STATUS DA OBRA", "OBSERVAÇÕES",
]


def _dados_reais() -> dict:
    with open(CAMINHO_PADRAO, encoding="utf-8") as arquivo:
        return json.load(arquivo)


class TestCamposReal(unittest.TestCase):
    def test_carrega_15_campos_na_ordem(self):
        campos = carregar_campos()
        self.assertEqual([c.rotulo for c in campos.lista], ORDEM_ROTULOS)
        self.assertEqual(len(campos.lista), 15)

    def test_comandos_padrao(self):
        campos = carregar_campos()
        self.assertEqual(campos.comandos, {"report": ["report", "novo"], "formulario": ["formulario"]})

    def test_normalizar(self):
        self.assertEqual(normalizar("Município "), "MUNICIPIO")
        self.assertEqual(normalizar("  km   inicial "), "KM INICIAL")

    def test_mensagem_lembrete_com_data(self):
        texto = carregar_campos().mensagem("lembrete", data="14/12/2026")
        self.assertIn("/report", texto)
        self.assertIn("14/12/2026", texto)
        self.assertIn("/formulario", texto)

    def test_mensagem_enviado_usa_novo(self):
        self.assertIn("/novo", carregar_campos().mensagem("enviado"))


class TestCamposInvalidos(unittest.TestCase):
    def _carregar_com(self, alterar) -> None:
        dados = _dados_reais()
        alterar(dados)
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "campos.json")
            with open(caminho, "w", encoding="utf-8") as arquivo:
                json.dump(dados, arquivo, ensure_ascii=False)
            carregar_campos(caminho)

    def _afirma_erro(self, alterar) -> None:
        with self.assertRaises(ErroCampos):
            self._carregar_com(alterar)

    def test_json_invalido(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "campos.json")
            with open(caminho, "w", encoding="utf-8") as arquivo:
                arquivo.write("{ isto não é json")
            with self.assertRaises(ErroCampos):
                carregar_campos(caminho)

    def test_versao_vazia(self):
        self._afirma_erro(lambda d: d.update(versao="  "))

    def test_chave_repetida(self):
        self._afirma_erro(lambda d: d["campos"][1].update(chave="equipe"))

    def test_chave_fora_do_padrao(self):
        self._afirma_erro(lambda d: d["campos"][1].update(chave="Setor"))

    def test_apelido_igual_a_rotulo_de_outro_campo(self):
        self._afirma_erro(lambda d: d["campos"][0].update(apelidos=["município"]))

    def test_zero_campos_ativos(self):
        def desativar(d):
            for campo in d["campos"]:
                campo["ativo"] = False
        self._afirma_erro(desativar)

    def test_falta_mensagem_obrigatoria(self):
        self._afirma_erro(lambda d: d["mensagens"].pop("lembrete"))

    def test_comando_fixo_reservado(self):
        self._afirma_erro(lambda d: d["comandos"]["report"].append("cancelar"))

    def test_comando_com_maiuscula(self):
        self._afirma_erro(lambda d: d["comandos"]["report"].__setitem__(0, "Report"))

    def test_lista_de_comandos_vazia(self):
        self._afirma_erro(lambda d: d["comandos"].update(formulario=[]))

    def test_comando_repetido_entre_listas(self):
        self._afirma_erro(lambda d: d["comandos"]["formulario"].append("novo"))

    def test_marcador_desconhecido_em_mensagem(self):
        self._afirma_erro(lambda d: d["mensagens"].update(repeticao="Envie /{cmd_x}"))

    def test_campo_inativo_some_da_lista(self):
        def desativar_setor(d):
            d["campos"][1]["ativo"] = False
        dados = _dados_reais()
        desativar_setor(dados)
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "campos.json")
            with open(caminho, "w", encoding="utf-8") as arquivo:
                json.dump(dados, arquivo, ensure_ascii=False)
            campos = carregar_campos(caminho)
        self.assertNotIn("SETOR", [c.rotulo for c in campos.lista])
        self.assertEqual(len(campos.lista), 14)


if __name__ == "__main__":
    unittest.main()
