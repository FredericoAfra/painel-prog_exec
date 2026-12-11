"""Ponto de entrada do bot de report diário.

Uso:
    python bot_report.py [--env CAMINHO] [--verificar] [--sem-token] [--uma-vez]

--env     é relativo ao diretório atual (padrão: <pasta do script>/.env). Os
          caminhos DENTRO do .env (DADOS_DIR, BACKUP_DIR, CAMPOS_ARQUIVO) são
          relativos à pasta do script.
--verificar  confere config, campos e banco, imprime um resumo e sai (sem rede).
--sem-token  com --verificar, não exige TELEGRAM_TOKEN/ADMIN_IDS.
--uma-vez    roda um único ciclo e sai (diagnóstico).
Sem opção: roda até Ctrl+C / SIGTERM.

Códigos de saída: 0 ok, 1 erro de configuração, 2 token com webhook, 3 já rodando.
"""

import argparse
import logging
import os
import signal
import sys
import threading
from pathlib import Path

PASTA = os.path.dirname(os.path.abspath(__file__))
if PASTA not in sys.path:
    sys.path.insert(0, PASTA)

from botreport import banco as bd
from botreport.app import (COD_ERRO, COD_OK, COD_TRAVADO, App, ErroInstancia, Trava,
                           configurar_log)
from botreport.campos import ErroCampos, carregar_campos
from botreport.config import ErroConfig, carregar_config
from botreport.telegram_api import ErroRede, ErroTelegram, TelegramAPI


def _resumo(cfg, campos, exigir_token: bool) -> str:
    dias = ",".join(n for n, i in (("seg", 0), ("ter", 1), ("qua", 2), ("qui", 3),
                                   ("sex", 4), ("sab", 5), ("dom", 6))
                    if i in cfg.lembrete_dias)
    rep = cfg.lembrete_repetir.strftime("%H:%M") if cfg.lembrete_repetir else "desligada"
    return "\n".join([
        "Configuração OK.",
        f"Modo: {cfg.modo} (autorização: {cfg.autorizacao})",
        f"Lembrete: {cfg.lembrete_hora:%H:%M} até {cfg.lembrete_ate:%H:%M}, dias {dias}, "
        f"repetição {rep}",
        f"Backup: {cfg.backup_hora:%H:%M} (mantém {cfg.backup_manter_dias} dias)",
        f"Fuso: {cfg.fuso}",
        f"Campos: {len(campos.lista)} (versão {campos.versao})",
        f"Pasta de dados: {cfg.dados_dir}",
        "Token: " + ("configurado (***)" if cfg.token else "não informado"
                     + ("" if exigir_token else " (não exigido)")),
        f"Administradores: {len(cfg.admin_ids)}",
    ])


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Bot de report diário (Telegram).")
    p.add_argument("--env", default=None)
    p.add_argument("--verificar", action="store_true")
    p.add_argument("--sem-token", action="store_true")
    p.add_argument("--uma-vez", action="store_true")
    a = p.parse_args(argv)

    caminho_env = Path(a.env).resolve() if a.env else Path(PASTA) / ".env"
    exigir_token = not (a.verificar and a.sem_token)
    try:
        cfg = carregar_config(Path(PASTA), caminho_env, exigir_token=exigir_token)
        campos = carregar_campos(str(cfg.campos_arquivo))
    except (ErroConfig, ErroCampos, OSError) as e:
        print(f"Erro: {e}")
        return COD_ERRO

    if a.verificar:
        try:
            bd.abrir(cfg.dados_dir / bd.NOME_BANCO).fechar()
        except Exception as e:
            print(f"Erro ao abrir o banco: {type(e).__name__}: {e}")
            return COD_ERRO
        print(_resumo(cfg, campos, exigir_token))
        return COD_OK

    trava = Trava(cfg.dados_dir / "bot.lock")
    try:
        trava.adquirir()
    except ErroInstancia as e:
        print(e)
        return COD_TRAVADO
    banco = None
    try:
        configurar_log(cfg)
        log = logging.getLogger("botreport")
        banco = bd.abrir(cfg.dados_dir / bd.NOME_BANCO)
        app = App(cfg, campos, TelegramAPI(cfg.token), banco)
        parar = threading.Event()

        def sinal(_n, _f):
            parar.set()

        signal.signal(signal.SIGINT, sinal)
        signal.signal(signal.SIGTERM, sinal)
        if hasattr(signal, "SIGBREAK"):
            signal.signal(signal.SIGBREAK, sinal)

        if a.uma_vez:
            try:
                codigo = app.preparar()
                if codigo is None:
                    n = app.ciclo()
                    log.info("Ciclo único concluído: %d update(s).", n)
                    codigo = COD_OK
            except (ErroRede, ErroTelegram) as e:
                log.error("Falha no ciclo único: %s", e)
                codigo = COD_ERRO
            return codigo
        return app.executar(parar)
    finally:
        if banco is not None:
            banco.fechar()
        trava.liberar()


if __name__ == "__main__":
    sys.exit(main())
