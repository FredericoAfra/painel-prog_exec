"""Testes do scripts/testar_acesso.py: respostas gravadas ou servidor HTTP local; sem rede externa, sem segredos."""
import base64
import contextlib
import io
import json
import shutil
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from scripts import testar_acesso as t


def jwt(role: str) -> str:
    def b(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    return f"{b({'alg': 'HS256'})}.{b({'role': role})}.assinaturafalsa"


NEGADO = {"status": 401, "corpo": {"code": "42501", "message": "permission denied"}}


def respostas_ok() -> dict:
    r = {}
    for nome in t.LEITURA + t.VIEWS:
        r[f"GET /{nome}"] = {"status": 200, "corpo": [{"x": 1}]}
    r["GET /motivos"] = {"status": 200, "corpo": [{"id": i} for i in range(10)]}
    r["GET /v_painel_meta"] = {"status": 200, "corpo": [{"agora": "2026-12-14T10:00:00-03:00"}]}
    r["POST /rpc/fn_execucao_programacao"] = {"status": 200, "corpo": []}
    r["GET /equipe_alias"] = {"status": 401, "corpo": {"code": "42501"}}
    for tab in t.CORPOS_INVALIDOS:
        for m in ("POST", "PATCH", "DELETE"):
            r[f"{m} /{tab}"] = dict(NEGADO)
    for f in t.FUNCOES_SINC:
        r[f"POST /rpc/{f}"] = dict(NEGADO)
    return r


class TestarAcesso(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.chave = jwt("anon")

    def rodar(self, respostas, chave=None):
        arq = self.tmp / "sim.json"
        arq.write_text(json.dumps({"chave": chave or self.chave, "respostas": respostas}), encoding="utf-8")
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(saida):
            codigo = t.main(["--simular", str(arq)])
        return codigo, saida.getvalue()

    def test_tudo_certo_sai_0(self):
        codigo, saida = self.rodar(respostas_ok())
        self.assertEqual(codigo, 0, saida)
        self.assertNotIn("FALHOU", saida)
        self.assertNotIn(self.chave, saida)

    def test_cobre_todos_os_objetos(self):
        _, saida = self.rodar(respostas_ok())
        for nome in t.LEITURA + t.VIEWS + t.FUNCOES_SINC + ("equipe_alias", "fn_execucao_programacao"):
            self.assertIn(nome, saida)
        self.assertEqual(saida.count("escrita anônima negada"), 7)

    def test_insert_anonimo_400_sai_1(self):
        r = respostas_ok()
        r["POST /programacao"] = {"status": 400, "corpo": {"code": "23502"}}
        codigo, saida = self.rodar(r)
        self.assertEqual(codigo, 1)
        self.assertIn("FALHOU — escrita anônima negada em programacao", saida)

    def test_insert_201_sai_1(self):
        r = respostas_ok()
        r["POST /fiscais"] = {"status": 201, "corpo": None}
        codigo, saida = self.rodar(r)
        self.assertEqual(codigo, 1)
        self.assertIn("ACEITA", saida)

    def test_equipe_alias_com_linhas_falha_e_vazia_passa(self):
        r = respostas_ok()
        r["GET /equipe_alias"] = {"status": 200, "corpo": []}
        codigo, saida = self.rodar(r)
        self.assertEqual(codigo, 0)
        self.assertIn("vazia", saida)
        r["GET /equipe_alias"] = {"status": 200, "corpo": [{"nome": "A"}]}
        self.assertEqual(self.rodar(r)[0], 1)

    def test_funcao_sinc_aceita_ou_404_pgrst202(self):
        r = respostas_ok()
        r["POST /rpc/prog_sinc_lote"] = {"status": 404, "corpo": {"code": "PGRST202"}}
        codigo, saida = self.rodar(r)
        self.assertEqual(codigo, 0)
        self.assertIn("PGRST202", saida)
        r["POST /rpc/prog_sinc_lote"] = {"status": 200, "corpo": {}}
        self.assertEqual(self.rodar(r)[0], 1)

    def test_leituras_motivos_e_meta(self):
        r = respostas_ok()
        r["GET /motivos"] = {"status": 200, "corpo": [{"id": 1}]}
        self.assertEqual(self.rodar(r)[0], 1)
        r = respostas_ok()
        r["GET /v_painel_meta"] = {"status": 200, "corpo": [{"agora": "2026-12-14T10:00:00+00:00"}]}
        self.assertEqual(self.rodar(r)[0], 1)

    def test_chave_secreta_falha_sem_vazar(self):
        segredo = jwt("service_role")
        codigo, saida = self.rodar(respostas_ok(), chave=segredo)
        self.assertEqual(codigo, 1)
        self.assertNotIn(segredo, saida)

    def test_requisitar_contra_servidor_local(self):
        visto = {}

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                visto["path"] = self.path
                visto["body"] = self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(401)
                self.end_headers()
                self.wfile.write(b'{"code":"42501"}')

            def log_message(self, *a):
                pass

        srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        st, _, corpo = t.requisitar(f"http://127.0.0.1:{srv.server_port}", t.montar_cabecalhos(self.chave),
                                    "POST", "/programacao", None, {"equipe": "X"})
        self.assertEqual((st, t.codigo_de(corpo)), (401, "42501"))
        self.assertEqual(visto["path"], "/rest/v1/programacao")


if __name__ == "__main__":
    unittest.main()
