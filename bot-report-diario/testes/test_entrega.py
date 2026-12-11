"""Testes de entrega: sintaxe 3.10, imports só da stdlib, sem segredos/dados no git e no zip."""

import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

PASTA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCAIS = {"botreport", "testes", "verificar_conexao", "exportar", "backup", "bot_report", "empacotar", "servico"}
PADRAO_TOKEN = re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b")
IGNORADAS = {"__pycache__", "dados", "dist", "backups", "wheelhouse", ".git"}


def _py_da_pasta():
    for atual, subdirs, arquivos in os.walk(PASTA):
        subdirs[:] = [d for d in subdirs if d not in IGNORADAS]
        for nome in arquivos:
            if nome.endswith(".py"):
                yield os.path.join(atual, nome)


def _git_ls_files():
    """Lista de arquivos rastreados da pasta, ou None se o git não estiver disponível."""
    try:
        raiz = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], cwd=PASTA,
            capture_output=True, text=True, timeout=30,
        )
        if raiz.returncode != 0:
            return None, None
        raiz = raiz.stdout.strip()
        rel = os.path.relpath(PASTA, raiz).replace(os.sep, "/")
        r = subprocess.run(
            ["git", "ls-files", rel], cwd=raiz,
            capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None, None
    if r.returncode != 0:
        return None, None
    return raiz, [l for l in r.stdout.splitlines() if l.strip()]


class TestEntrega(unittest.TestCase):
    def test_1_sintaxe_python_3_10(self):
        for caminho in _py_da_pasta():
            with open(caminho, encoding="utf-8") as f:
                fonte = f.read()
            try:
                ast.parse(fonte, filename=caminho, feature_version=(3, 10))
            except SyntaxError as e:
                self.fail(f"{caminho}: {e}")

    def test_2_imports_so_stdlib_ou_locais(self):
        permitidos = set(sys.stdlib_module_names) | LOCAIS
        for caminho in _py_da_pasta():
            with open(caminho, encoding="utf-8") as f:
                arvore = ast.parse(f.read())
            for no in ast.walk(arvore):
                if isinstance(no, ast.Import):
                    nomes = [a.name.split(".")[0] for a in no.names]
                elif isinstance(no, ast.ImportFrom) and no.level == 0 and no.module:
                    nomes = [no.module.split(".")[0]]
                else:
                    continue
                for n in nomes:
                    self.assertIn(n, permitidos, f"{caminho}: import externo '{n}'")

    def test_3_requirements_sem_pacotes(self):
        with open(os.path.join(PASTA, "requirements.txt"), encoding="utf-8") as f:
            for linha in f:
                s = linha.strip()
                self.assertTrue(not s or s.startswith("#"), f"requirements.txt tem pacote: {s}")

    def test_4_git_nao_rastreia_dados_nem_segredos(self):
        raiz, arquivos = _git_ls_files()
        if arquivos is None:
            self.skipTest("git indisponível")
        for rel in arquivos:
            partes = rel.split("/")
            nome = partes[-1]
            self.assertFalse(nome.startswith(".env") and nome != ".env.exemplo", rel)
            self.assertFalse(nome.endswith((".sqlite3", ".db", ".csv", ".log")), rel)
            self.assertFalse({"dados", "backups"} & set(partes[:-1]), rel)

    def test_5_sem_token_em_arquivos_rastreados(self):
        raiz, arquivos = _git_ls_files()
        if arquivos is None:
            caminhos = [os.path.join(PASTA, *r.split("/")) for r in self._lista_local()]
        else:
            caminhos = [os.path.join(raiz, *r.split("/")) for r in arquivos]
        for caminho in caminhos:
            if not os.path.isfile(caminho):
                continue
            with open(caminho, "rb") as f:
                dados = f.read()
            if b"\x00" in dados:
                continue
            texto = dados.decode("utf-8", errors="ignore")
            self.assertIsNone(PADRAO_TOKEN.search(texto), f"possível token em {caminho}")

    @staticmethod
    def _lista_local():
        sys.path.insert(0, PASTA)
        try:
            import empacotar
            return empacotar.listar_arquivos(PASTA)
        finally:
            sys.path.remove(PASTA)

    def test_6_zip_sem_segredos_e_com_essenciais(self):
        with tempfile.TemporaryDirectory() as tmp:
            copia = os.path.join(tmp, "bot-report-diario")
            shutil.copytree(
                PASTA, copia,
                ignore=shutil.ignore_patterns(
                    "dados", "dist", "backups", "__pycache__", "wheelhouse", ".env*", "*.sqlite3"
                ),
            )
            with open(os.path.join(copia, ".env"), "w", encoding="utf-8") as f:
                f.write("TELEGRAM_TOKEN=falso\n")
            shutil.copy2(os.path.join(PASTA, ".env.exemplo"), os.path.join(copia, ".env.exemplo"))
            for variante in (".env.local", ".env.backup", ".env.bak"):
                with open(os.path.join(copia, variante), "w", encoding="utf-8") as f:
                    f.write("TELEGRAM_TOKEN=falso\n")
            os.makedirs(os.path.join(copia, "dados"))
            with open(os.path.join(copia, "dados", "x.sqlite3"), "wb") as f:
                f.write(b"falso")
            r = subprocess.run(
                [sys.executable, os.path.join(copia, "empacotar.py"), "--zip"],
                cwd=copia, capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            zips = [n for n in os.listdir(os.path.join(copia, "dist")) if n.endswith(".zip")]
            self.assertEqual(len(zips), 1, zips)
            with zipfile.ZipFile(os.path.join(copia, "dist", zips[0])) as z:
                nomes = z.namelist()
            prefixo = "bot-report-diario/"
            rel = {n[len(prefixo):] for n in nomes if n.startswith(prefixo)}
            self.assertNotIn(".env", rel)
            self.assertEqual({n for n in rel if n.startswith(".env")}, {".env.exemplo"}, rel)
            self.assertFalse([n for n in rel if n.startswith("dados/") or n.endswith(".sqlite3")], rel)
            self.assertFalse([n for n in rel if n.startswith(("dist/", "backups/"))], rel)
            obrigatorios = [".env.exemplo", "bot_report.py", "campos.json"]
            if os.path.exists(os.path.join(PASTA, "LEIAME.md")):
                obrigatorios.append("LEIAME.md")
            for o in obrigatorios:
                self.assertIn(o, rel)

    def test_7_gitignore_local(self):
        with open(os.path.join(PASTA, ".gitignore"), encoding="utf-8") as f:
            linhas = {l.strip() for l in f}
        self.assertIn(".env", linhas)
        self.assertIn("dados/", linhas)


if __name__ == "__main__":
    unittest.main()
