"""Checagens estáticas dos scripts de serviço (servico/windows e servico/linux).

Nada aqui instala, registra ou inicia serviço/tarefa: só sintaxe, codificação,
fins de linha, conteúdo do .service, ausência de comandos destrutivos contra
dados/ e .env e, com bash disponível, a função de cópia do instalador Linux em
pastas temporárias.
"""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent
SERVICO = PASTA / "servico"
WIN = SERVICO / "windows"
LINUX = SERVICO / "linux"

PS1 = [WIN / "instalar_servico.ps1", WIN / "remover_servico.ps1"]
CMD = [WIN / "iniciar_bot.cmd"]
SH = [LINUX / "instalar_servico.sh", LINUX / "remover_servico.sh"]
UNIT = LINUX / "bot-report-diario.service"
TODOS = PS1 + CMD + SH + [UNIT]

# comandos que apagam, esvaziam ou sobrescrevem
APAGA = re.compile(
    r"\b(rm|rmdir|unlink|shred|truncate|del|erase|rd|ri|Remove-Item|Clear-Content|"
    r"Set-Content|Out-File|Clear-Item)\b", re.IGNORECASE)
# o que precisa ser preservado (inclui as variáveis que apontam para a pasta do bot)
PROTEGIDO = re.compile(
    r"dados|\.env|backups|/opt/bot-report-diario|\$DESTINO|\$\{DESTINO|\$origem|"
    r"\$\{origem|\$Pasta|%~dp0", re.IGNORECASE)
RECURSIVO = re.compile(r"\brm\s+-\w*[rR]|-Recurse\b|\brd\s+/s|\brmdir\s+/s|\bdel\s+/s",
                       re.IGNORECASE)
REDIRECIONA = re.compile(r">\s*\"?\S*(\.env|dados)", re.IGNORECASE)


def linhas_destrutivas(texto: str) -> list[str]:
    ruins = []
    for linha in texto.splitlines():
        if RECURSIVO.search(linha):
            ruins.append(linha)
        elif APAGA.search(linha) and PROTEGIDO.search(linha):
            ruins.append(linha)
        elif REDIRECIONA.search(linha):
            ruins.append(linha)
    return ruins


def _powershell():
    for nome in ("powershell", "pwsh"):
        exe = shutil.which(nome)
        if exe:
            return exe
    return None


def _bash():
    """Devolve um bash que enxerga caminhos do Python (Git Bash/Linux), ou None."""
    exe = shutil.which("bash")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "-c", 'test -d "$0"', PASTA.as_posix()],
                           capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return exe if r.returncode == 0 else None


class TestArquivos(unittest.TestCase):
    def test_todos_existem(self):
        for p in TODOS:
            self.assertTrue(p.is_file(), f"falta {p}")

    def test_ps1_ascii_ou_utf8_com_bom(self):
        # PowerShell 5.1 lê .ps1 sem BOM como ANSI e estraga acentos.
        for p in PS1:
            b = p.read_bytes()
            if not b.startswith(b"\xef\xbb\xbf"):
                self.assertTrue(b.isascii(), f"{p.name}: não-ASCII sem BOM UTF-8")
            b.decode("utf-8-sig")

    def test_cmd_ascii(self):
        for p in CMD:
            self.assertTrue(p.read_bytes().isascii(), f"{p.name} deve ser só ASCII")

    def test_sh_e_service_sem_crlf(self):
        for p in SH + [UNIT]:
            self.assertNotIn(b"\r", p.read_bytes(), f"{p.name} tem CR (precisa ser LF)")

    def test_sh_shebang_e_modo_estrito(self):
        for p in SH:
            texto = p.read_text(encoding="utf-8")
            self.assertTrue(texto.startswith("#!/usr/bin/env bash\n"), p.name)
            self.assertIn("set -euo pipefail", texto, p.name)

    def test_service(self):
        texto = UNIT.read_text(encoding="utf-8")
        linhas = {l.strip() for l in texto.splitlines()}
        for esperado in ("Restart=always", "WorkingDirectory=/opt/bot-report-diario",
                         "User=botreport", "Type=simple", "RestartSec=10",
                         "After=network-online.target", "Wants=network-online.target",
                         "ExecStart=/usr/bin/python3 /opt/bot-report-diario/bot_report.py",
                         "Environment=PYTHONUNBUFFERED=1", "WantedBy=multi-user.target",
                         "RestartPreventExitStatus=1 2 3"):
            self.assertIn(esperado, linhas)

    def test_instalador_windows_configuracao(self):
        texto = PS1[0].read_text(encoding="utf-8-sig")
        for trecho in ("-AtStartup", "-ExecutionTimeLimit ([TimeSpan]::Zero)",
                       "-RestartCount 999", "-RestartInterval (New-TimeSpan -Minutes 1)",
                       "-StartWhenAvailable", "-MultipleInstances IgnoreNew",
                       "-AllowStartIfOnBatteries", "-DontStopIfGoingOnBatteries",
                       "RunLevel Highest", "--verificar", "Start-ScheduledTask",
                       "Get-Credential", "-WorkingDirectory $Pasta"):
            self.assertIn(trecho, texto)


class TestNadaDestrutivo(unittest.TestCase):
    def test_detector_pega_exemplos_ruins(self):
        for ruim in ('rm -rf "$DESTINO/dados"', "rm -f .env", "rm -r /opt/x",
                     "Remove-Item -Recurse $Pasta", "Remove-Item .env",
                     'del /q "%~dp0..\\..\\dados\\x"', "rd /s /q dados",
                     "echo x > .env", "Set-Content -Path .env -Value ''"):
            self.assertTrue(linhas_destrutivas(ruim), ruim)
        self.assertFalse(linhas_destrutivas('rm -f -- "$UNIDADE"'))

    def test_scripts_nao_apagam_dados_nem_env(self):
        for p in TODOS:
            ruins = linhas_destrutivas(p.read_text(encoding="utf-8-sig"))
            self.assertEqual(ruins, [], f"{p.name}: comando destrutivo")

    def test_unico_rm_do_linux_e_o_da_unidade(self):
        for p in SH:
            for linha in p.read_text(encoding="utf-8").splitlines():
                if re.search(r"\brm\b", linha) and not linha.lstrip().startswith("#"):
                    self.assertIn('"$UNIDADE"', linha, f"{p.name}: {linha}")


class TestSintaxe(unittest.TestCase):
    def test_ps1_parser(self):
        exe = _powershell()
        if not exe:
            self.skipTest("PowerShell indisponível")
        comando = (
            "$t=$null; $e=$null; "
            "[void][System.Management.Automation.Language.Parser]::ParseFile("
            "$env:ARQ_PS1, [ref]$t, [ref]$e); "
            "if ($e) { $e | ForEach-Object { $_.Extent.StartLineNumber.ToString() + ': ' "
            "+ $_.Message }; exit 1 }; exit 0")
        for p in PS1:
            env = dict(os.environ, ARQ_PS1=str(p))
            r = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", comando],
                               capture_output=True, text=True, env=env, timeout=120)
            self.assertEqual(r.returncode, 0, f"{p.name}: {r.stdout}{r.stderr}")

    def test_sh_bash_n(self):
        exe = shutil.which("bash")
        try:
            ok = bool(exe) and subprocess.run([exe, "-c", "exit 0"], capture_output=True,
                                              timeout=30).returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        if not ok:
            self.skipTest("bash indisponível")
        for p in SH:
            # pela entrada padrão: não depende de o bash entender caminhos do Windows
            r = subprocess.run([exe, "-n"], input=p.read_bytes(), capture_output=True,
                               timeout=60)
            self.assertEqual(r.returncode, 0, f"{p.name}: {r.stderr!r}")


class TestCopiaLinux(unittest.TestCase):
    """Roda só a função copiar_pasta do instalador (via source), em pastas temporárias."""

    def setUp(self):
        self.bash = _bash()
        if not self.bash:
            self.skipTest("bash utilizável indisponível")
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        self.origem = self.raiz / "origem"
        self.destino = self.raiz / "destino"
        for rel, conteudo in {"bot_report.py": "novo", "botreport/app.py": "novo",
                              ".env": "TOKEN_NOVO", "dados/relatorios.sqlite3": "banco novo",
                              "backups/b1": "novo", "__pycache__/x.pyc": "lixo",
                              "servico/linux/x.sh": "novo"}.items():
            f = self.origem / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(conteudo, encoding="utf-8")
        self.destino.mkdir()

    def tearDown(self):
        if hasattr(self, "tmp"):
            self.tmp.cleanup()

    # "$0" = "teste" (e não o caminho do script): com $0 igual ao script, o guard
    # do instalador executaria main(), que exige root e aborta.
    def copiar(self):
        r = subprocess.run(
            [self.bash, "-c", 'source "$1" && copiar_pasta "$2" "$3"', "teste",
             SH[0].as_posix(), self.origem.as_posix(), self.destino.as_posix()],
            capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def ler(self, rel):
        return (self.destino / rel).read_text(encoding="utf-8")

    def test_preserva_env_dados_e_backups_existentes(self):
        for rel, conteudo in {".env": "TOKEN_ANTIGO", "dados/relatorios.sqlite3": "banco antigo",
                              "dados/outro": "so no destino", "backups/b0": "antigo",
                              "botreport/app.py": "velho"}.items():
            f = self.destino / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(conteudo, encoding="utf-8")
        saida = self.copiar()
        self.assertEqual(self.ler(".env"), "TOKEN_ANTIGO")
        self.assertEqual(self.ler("dados/relatorios.sqlite3"), "banco antigo")
        self.assertEqual(self.ler("dados/outro"), "so no destino")
        self.assertFalse((self.destino / "backups/b1").exists())
        self.assertEqual(self.ler("backups/b0"), "antigo")
        # o código é atualizado
        self.assertEqual(self.ler("botreport/app.py"), "novo")
        self.assertEqual(self.ler("bot_report.py"), "novo")
        self.assertEqual(self.ler("servico/linux/x.sh"), "novo")
        self.assertFalse((self.destino / "__pycache__").exists())
        self.assertIn("mantido (já existe no destino): .env", saida)

    def test_preserva_campos_json_do_destino(self):
        (self.origem / "campos.json").write_text("campos do pacote", encoding="utf-8")
        (self.destino / "campos.json").write_text("campos editados", encoding="utf-8")
        saida = self.copiar()
        self.assertEqual(self.ler("campos.json"), "campos editados")
        self.assertEqual(self.ler("campos.json.novo"), "campos do pacote")
        self.assertIn("mantido: campos.json (o do pacote foi salvo como campos.json.novo)", saida)

    def test_campos_json_copiado_quando_falta(self):
        (self.origem / "campos.json").write_text("campos do pacote", encoding="utf-8")
        self.copiar()
        self.assertEqual(self.ler("campos.json"), "campos do pacote")
        self.assertFalse((self.destino / "campos.json.novo").exists())

    def test_copia_env_e_dados_quando_faltam(self):
        self.copiar()
        self.assertEqual(self.ler(".env"), "TOKEN_NOVO")
        self.assertEqual(self.ler("dados/relatorios.sqlite3"), "banco novo")
        self.assertEqual(self.ler("botreport/app.py"), "novo")

    def test_source_nao_executa_main(self):
        r = subprocess.run([self.bash, "-c", 'source "$1" && echo carregado', "teste",
                            SH[0].as_posix()],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "carregado")


if __name__ == "__main__":
    unittest.main()
