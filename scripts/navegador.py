"""Chrome/Edge headless para conferir a tela (adaptado de ../painel-indicadores/scripts/rodar_js.py).

- dump_dom(url, ...)  -> HTML final da página (--dump-dom).
- Sessao(...)         -> controle por DevTools Protocol (cliques reais, histórico, console), só stdlib.

Sem dependências: o cliente WebSocket é mínimo (texto, sem fragmentação de envio).
"""

import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

NAVEGADORES = [
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
]


def localizar():
    """Caminho do Chrome/Edge; levanta RuntimeError se não houver."""
    for n in NAVEGADORES:
        if Path(n).exists():
            return n
    raise RuntimeError("Nenhum Chrome/Edge encontrado: " + "; ".join(NAVEGADORES))


def dump_dom(url, largura=1440, altura=900, espera_ms=5000, timeout=120):
    """HTML final de `url` após `espera_ms` de tempo virtual."""
    tmp = Path(tempfile.mkdtemp(prefix="navegador_"))
    try:
        cmd = [localizar(), "--headless=new", "--disable-gpu", "--no-first-run",
               "--allow-file-access-from-files", f"--window-size={largura},{altura}",
               f"--user-data-dir={tmp / 'perfil'}", f"--virtual-time-budget={int(espera_ms)}",
               "--dump-dom", url]
        r = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return r.stdout.decode("utf-8", "replace")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- WebSocket mínimo
class _WS:
    def __init__(self, url):
        assert url.startswith("ws://")
        host, _, caminho = url[5:].partition("/")
        h, _, p = host.partition(":")
        self.s = socket.create_connection((h, int(p)), timeout=30)
        chave = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /{caminho} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\n"
                        f"Connection: Upgrade\r\nSec-WebSocket-Key: {chave}\r\n"
                        "Sec-WebSocket-Version: 13\r\n\r\n").encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            c = self.s.recv(4096)
            if not c:
                raise RuntimeError("WebSocket recusado")
            resp += c
        if b" 101 " not in resp.split(b"\r\n")[0]:
            raise RuntimeError("WebSocket recusado: " + resp[:200].decode("latin1"))
        self.buf = resp.split(b"\r\n\r\n", 1)[1]

    def _ler(self, n):
        while len(self.buf) < n:
            c = self.s.recv(65536)
            if not c:
                raise RuntimeError("Conexão fechada")
            self.buf += c
        d, self.buf = self.buf[:n], self.buf[n:]
        return d

    def enviar(self, texto):
        dados = texto.encode("utf-8")
        cab = bytearray([0x81])
        n = len(dados)
        if n < 126:
            cab.append(0x80 | n)
        elif n < 65536:
            cab += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            cab += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        cab += mask
        self.s.sendall(bytes(cab) + bytes(b ^ mask[i % 4] for i, b in enumerate(dados)))

    def receber(self, timeout=None):
        """Próxima mensagem de texto (str) ou None se esgotar o tempo."""
        self.s.settimeout(timeout)
        try:
            msg = b""
            while True:
                b1, b2 = self._ler(2)
                op, n = b1 & 0x0F, b2 & 0x7F
                if n == 126:
                    n = struct.unpack(">H", self._ler(2))[0]
                elif n == 127:
                    n = struct.unpack(">Q", self._ler(8))[0]
                corpo = self._ler(n)
                if op == 8:
                    raise RuntimeError("Conexão fechada pelo navegador")
                if op in (1, 0):
                    msg += corpo
                    if b1 & 0x80:
                        return msg.decode("utf-8", "replace")
        except socket.timeout:
            return None
        finally:
            self.s.settimeout(30)

    def fechar(self):
        try:
            self.s.close()
        except OSError:
            pass


class Sessao:
    """Navegador headless controlado por DevTools Protocol. Use com `with`."""

    def __init__(self, largura=1440, altura=900):
        self.largura, self.altura = largura, altura
        self.console = []     # [(tipo, texto)] de erros/avisos/exceções
        self._id = 0
        self._fila = []

    def __enter__(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="navegador_cdp_"))
        cmd = [localizar(), "--headless=new", "--disable-gpu", "--no-first-run",
               "--allow-file-access-from-files", "--remote-debugging-port=0",
               "--remote-allow-origins=*", f"--window-size={self.largura},{self.altura}",
               f"--user-data-dir={self.tmp / 'perfil'}", "about:blank"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        arq = self.tmp / "perfil" / "DevToolsActivePort"
        for _ in range(100):
            if arq.exists() and len(arq.read_text().split()) >= 2:
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("DevToolsActivePort não apareceu")
        porta = arq.read_text().split()[0]
        alvos = []
        for _ in range(50):
            alvos = [t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/list"))
                     if t.get("type") == "page"]
            if alvos:
                break
            time.sleep(0.1)
        self.ws = _WS(alvos[0]["webSocketDebuggerUrl"])
        for m in ("Page.enable", "Runtime.enable", "Log.enable"):
            self.cmd(m)
        return self

    def __exit__(self, *a):
        self.ws.fechar()
        self.proc.terminate()
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- protocolo
    def _evento(self, m):
        met, p = m.get("method"), m.get("params", {})
        if met == "Runtime.consoleAPICalled" and p.get("type") in ("error", "warning", "assert"):
            txt = " ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", []))
            self.console.append((p["type"], txt))
        elif met == "Runtime.exceptionThrown":
            d = p.get("exceptionDetails", {})
            self.console.append(("exception", (d.get("exception") or {}).get("description") or d.get("text", "")))
        elif met == "Log.entryAdded" and p.get("entry", {}).get("level") in ("error", "warning"):
            e = p["entry"]
            self.console.append(("log-" + e["level"], f'{e.get("text", "")} {e.get("url", "")}'.strip()))

    def cmd(self, metodo, **params):
        self._id += 1
        mid = self._id
        self.ws.enviar(json.dumps({"id": mid, "method": metodo, "params": params}))
        while True:
            txt = self.ws.receber(60)
            if txt is None:
                raise RuntimeError(f"Sem resposta a {metodo}")
            m = json.loads(txt)
            if m.get("id") == mid:
                if "error" in m:
                    raise RuntimeError(f"{metodo}: {m['error']}")
                return m.get("result", {})
            self._evento(m)

    def drenar(self, segundos=0.2):
        """Processa eventos pendentes (captura de console)."""
        fim = time.time() + segundos
        while time.time() < fim:
            txt = self.ws.receber(max(0.01, fim - time.time()))
            if txt:
                m = json.loads(txt)
                if "method" in m:
                    self._evento(m)

    # -- ações
    def js(self, expr):
        r = self.cmd("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError("JS: " + json.dumps(r["exceptionDetails"], ensure_ascii=False)[:300])
        return r["result"].get("value")

    def abrir(self, url):
        self.cmd("Page.navigate", url=url)
        self.drenar(0.3)

    def esperar(self, expr, timeout=10, o_que=""):
        """Espera `expr` (JS) ficar verdadeiro; devolve o valor ou levanta TimeoutError."""
        fim = time.time() + timeout
        while time.time() < fim:
            try:
                v = self.js(expr)
            except RuntimeError:
                v = None
            if v:
                return v
            self.drenar(0.1)
        raise TimeoutError(f"tempo esgotado esperando: {o_que or expr}")

    def clicar(self, seletor):
        """Clique real (mouse) no centro do elemento."""
        pos = self.js("(function(){var e=document.querySelector(%s);if(!e)return null;"
                      "e.scrollIntoView({block:'center'});var r=e.getBoundingClientRect();"
                      "return [r.left+r.width/2,r.top+r.height/2,r.width,r.height];})()" % json.dumps(seletor))
        if not pos or not pos[2] or not pos[3]:
            raise RuntimeError(f"Elemento não clicável: {seletor}")
        for tipo in ("mouseMoved", "mousePressed", "mouseReleased"):
            self.cmd("Input.dispatchMouseEvent", type=tipo, x=pos[0], y=pos[1],
                     button="left" if tipo != "mouseMoved" else "none", clickCount=1)
        self.drenar(0.2)

    def escolher(self, seletor, valor):
        """Seleciona opção de <select> e dispara 'change' (o popup nativo não existe em headless)."""
        ok = self.js("(function(){var e=document.querySelector(%s);if(!e)return false;e.value=%s;"
                     "if(e.value!==%s)return false;e.dispatchEvent(new Event('change',{bubbles:true}));return true;})()"
                     % (json.dumps(seletor), json.dumps(valor), json.dumps(valor)))
        if not ok:
            raise RuntimeError(f"Não foi possível selecionar {valor!r} em {seletor}")
        self.drenar(0.2)

    def digitar_data(self, seletor, valor):
        ok = self.js("(function(){var e=document.querySelector(%s);if(!e)return false;e.value=%s;"
                     "e.dispatchEvent(new Event('change',{bubbles:true}));return true;})()"
                     % (json.dumps(seletor), json.dumps(valor)))
        if not ok:
            raise RuntimeError(f"Campo não encontrado: {seletor}")
        self.drenar(0.2)

    _TECLAS = {"Enter": ("Enter", 13, "\r"), " ": ("Space", 32, " "), "Escape": ("Escape", 27, ""),
               "ArrowDown": ("ArrowDown", 40, ""), "ArrowUp": ("ArrowUp", 38, "")}

    def foco(self, seletor):
        """Põe o foco (element.focus) no elemento; True se o foco ficou nele."""
        return self.js("(function(){var e=document.querySelector(%s);if(!e)return false;e.focus();return document.activeElement===e;})()"
                       % json.dumps(seletor))

    def tecla(self, chave):
        """Tecla real (keyDown+keyUp) no elemento focado: 'Enter', ' ', 'Escape', 'ArrowDown'..."""
        code, vk, texto = self._TECLAS[chave]
        base = dict(key=chave, code=code, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk)
        self.cmd("Input.dispatchKeyEvent", type="keyDown", text=texto, **base) if texto else \
            self.cmd("Input.dispatchKeyEvent", type="rawKeyDown", **base)
        self.cmd("Input.dispatchKeyEvent", type="keyUp", **base)
        self.drenar(0.3)

    def voltar(self):
        self._historico(-1)

    def avancar(self):
        self._historico(+1)

    def _historico(self, delta):
        h = self.cmd("Page.getNavigationHistory")
        i = h["currentIndex"] + delta
        if not 0 <= i < len(h["entries"]):
            raise RuntimeError("Sem entrada de histórico")
        self.cmd("Page.navigateToHistoryEntry", entryId=h["entries"][i]["id"])
        self.drenar(0.4)
