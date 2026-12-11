#!/usr/bin/env bash
# Instala o bot de report diário como serviço systemd (inicia no boot, reinicia se cair).
#
# Uso (como root), a partir de qualquer pasta:
#     sudo bash servico/linux/instalar_servico.sh
#
# O que faz:
#   1. se a pasta do bot não for /opt/bot-report-diario, copia o código para lá
#      (cp -a). .env, dados/ e backups/ JÁ EXISTENTES no destino nunca são
#      sobrescritos: só são copiados se ainda não existirem lá. O campos.json
#      do destino também é mantido (o do pacote é salvo como campos.json.novo);
#   2. cria o usuário de sistema botreport (se não existir), passa a pasta para ele
#      e deixa o .env legível só pelo dono (chmod 600);
#   3. confere /usr/bin/python3 >= 3.10 e roda "bot_report.py --verificar" como
#      botreport; aborta se falhar (o serviço não é instalado);
#   4. instala o .service, habilita no boot e (re)inicia; mostra o status.
#
# Rodar de novo atualiza o código e reinicia o serviço, sem tocar em .env/dados.
# Nada aqui apaga arquivos. Para remover o serviço: remover_servico.sh.

set -euo pipefail

DESTINO=/opt/bot-report-diario
USUARIO=botreport
SERVICO=bot-report-diario
PY=/usr/bin/python3

erro() {
    echo "Erro: $*" >&2
    exit 1
}

# Copia o conteúdo de $1 para $2 (que deve existir) sem sobrescrever .env, dados/
# nem backups/ do destino: essas três entradas só são copiadas se faltarem lá.
# O campos.json existente no destino também é mantido (o do pacote vai para
# campos.json.novo).
# Escolha: laço explícito sobre as entradas do topo. "cp -a origem/. destino/"
# sobrescreveria tudo; "cp -an" deixaria o código velho no lugar numa atualização;
# rsync nem sempre está instalado; tar --exclude depende de regras de casamento
# de padrões que variam entre versões.
copiar_pasta() {
    local origem=$1 destino=$2 item nome
    [ -d "$origem" ] || erro "pasta de origem inexistente: $origem"
    [ -d "$destino" ] || erro "pasta de destino inexistente: $destino"
    shopt -s dotglob nullglob
    for item in "$origem"/*; do
        nome=$(basename "$item")
        case "$nome" in
            .env | dados | backups)
                if [ -e "$destino/$nome" ] || [ -L "$destino/$nome" ]; then
                    echo "  mantido (já existe no destino): $nome"
                else
                    cp -a "$item" "$destino/"
                    echo "  copiado (não existia no destino): $nome"
                fi
                ;;
            campos.json)
                # Pode ter sido editado no destino: não sobrescreve; o do pacote vira .novo.
                if [ -e "$destino/$nome" ]; then
                    cp -a "$item" "$destino/campos.json.novo"
                    echo "  mantido: campos.json (o do pacote foi salvo como campos.json.novo)"
                else
                    cp -a "$item" "$destino/"
                fi
                ;;
            __pycache__ | .git)
                ;;
            *)
                cp -a "$item" "$destino/"
                ;;
        esac
    done
    shopt -u dotglob nullglob
}

rodar_como_usuario() {
    if command -v runuser >/dev/null 2>&1; then
        runuser -u "$USUARIO" -- "$@"
    else
        su -s /bin/sh "$USUARIO" -c "$(printf '%q ' "$@")"
    fi
}

main() {
    [ "$(id -u)" -eq 0 ] || erro "rode como root: sudo bash $0"
    command -v systemctl >/dev/null 2>&1 || erro "systemctl não encontrado (este servidor usa systemd?)"

    local pasta_script origem
    pasta_script=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
    origem=$(cd "$pasta_script/../.." && pwd -P)
    [ -f "$origem/bot_report.py" ] || erro "não achei bot_report.py em $origem"
    [ -f "$pasta_script/$SERVICO.service" ] || erro "não achei $SERVICO.service em $pasta_script"
    echo "Pasta do bot (origem): $origem"

    # 1. código em /opt/bot-report-diario
    mkdir -p "$DESTINO"
    if [ "$(cd "$DESTINO" && pwd -P)" = "$origem" ]; then
        echo "O bot já está em $DESTINO; nada a copiar."
    else
        case "$DESTINO/" in
            "$origem"/*) erro "o destino $DESTINO fica dentro da origem $origem" ;;
        esac
        echo "Copiando para $DESTINO..."
        copiar_pasta "$origem" "$DESTINO"
    fi
    if [ ! -f "$DESTINO/.env" ]; then
        erro "falta $DESTINO/.env. Crie a partir do exemplo (cp $DESTINO/.env.exemplo $DESTINO/.env), preencha e rode de novo."
    fi

    # 2. usuário e permissões
    if ! id "$USUARIO" >/dev/null 2>&1; then
        echo "Criando o usuário de sistema $USUARIO..."
        useradd --system --no-create-home --shell /usr/sbin/nologin "$USUARIO"
    fi
    chown -R "$USUARIO": "$DESTINO"
    chmod 600 "$DESTINO/.env"

    # 3. python e configuração
    [ -x "$PY" ] || erro "$PY não encontrado (instale o python3)"
    if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
        erro "$($PY --version 2>&1) é antigo: o bot precisa de 3.10 ou mais novo"
    fi
    echo "Python: $($PY --version 2>&1)"
    echo "Conferindo a configuração (bot_report.py --verificar) como $USUARIO..."
    if ! (cd "$DESTINO" && rodar_como_usuario "$PY" "$DESTINO/bot_report.py" --verificar); then
        erro "a verificação falhou. Corrija $DESTINO/.env ou campos.json e rode de novo. O serviço não foi instalado."
    fi

    # 4. serviço
    install -m 0644 "$pasta_script/$SERVICO.service" "/etc/systemd/system/$SERVICO.service"
    systemctl daemon-reload
    systemctl enable "$SERVICO"
    # restart (e não só "enable --now"): numa reinstalação, carrega o código novo.
    systemctl restart "$SERVICO"
    sleep 3
    systemctl status "$SERVICO" --no-pager || true
    echo
    echo "Pronto. Log: journalctl -u $SERVICO -f   (ou $DESTINO/dados/logs/bot.log)"
    echo "Teste: mande /meuid ao bot pelo Telegram."
}

# Só executa quando chamado como script (o teste carrega as funções com "source").
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
    main "$@"
fi
