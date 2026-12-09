"""Verifica a conexão com o Telegram real (para rodar no servidor).

Uso:
    python verificar_conexao.py [--env CAMINHO]

Não chama getUpdates (pode rodar com o serviço ligado, sem conflito 409).
Nunca imprime o token. Sai com 0 se tudo certo e 1 caso contrário.
"""

import argparse
import os
import sys

PASTA = os.path.dirname(os.path.abspath(__file__))
if PASTA not in sys.path:
    sys.path.insert(0, PASTA)

from pathlib import Path

from botreport.config import ErroConfig, carregar_config
from botreport.telegram_api import ErroRede, ErroTelegram, TelegramAPI
from botreport.tempo import agora, fmt_data_hora, fuso

MSG_REDE = ("Sem acesso a api.telegram.org. Verifique internet, firewall ou "
            "proxy (HTTPS_PROXY).")
MSG_WEBHOOK = ("ATENÇÃO: este token tem webhook; o bot de report precisa de um "
               "bot próprio (ver LEIAME).")


def main(api=None, config=None, argv=None) -> int:
    if config is None:
        parser = argparse.ArgumentParser()
        parser.add_argument("--env", default=None)
        args = parser.parse_args(argv)
        try:
            config = carregar_config(
                Path(PASTA), Path(args.env) if args.env else None, exigir_token=True)
        except (ErroConfig, OSError) as e:
            print(e)
            return 1
    if api is None:
        api = TelegramAPI(config.token)

    try:
        eu = api.get_me()
        print(f"Bot: @{eu.get('username')} (id {eu.get('id')})")

        info = api.get_webhook_info() or {}
        if info.get("url"):
            print(MSG_WEBHOOK)
            return 1

        texto = ("Teste de conexão do bot de report: OK em "
                 + fmt_data_hora(agora(fuso(config.fuso))))
        falhou = False
        for admin in sorted(config.admin_ids):
            try:
                api.send_message(admin, texto)
                print(f"Administrador {admin}: OK")
            except ErroTelegram as e:
                falhou = True
                if e.codigo in (400, 403):
                    print(f"Administrador {admin}: erro {e.codigo}: o administrador "
                          "ainda não enviou /start ao bot.")
                else:
                    print(f"Administrador {admin}: erro {e.codigo}: {e.descricao}")
        return 1 if falhou else 0
    except ErroRede:
        print(MSG_REDE)
        return 1
    except ErroTelegram as e:
        if e.codigo == 401:
            print("O Telegram recusou o token (erro 401). Confira TELEGRAM_TOKEN.")
        else:
            print(f"O Telegram respondeu erro {e.codigo}: {e.descricao}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
