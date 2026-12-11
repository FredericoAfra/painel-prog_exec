#!/usr/bin/env bash
# Para e remove o serviço systemd do bot de report diário.
#
# Uso (como root):
#     sudo bash servico/linux/remover_servico.sh
#
# Só remove a unidade do systemd. NÃO apaga /opt/bot-report-diario, dados/
# (banco, logs, backups), o .env nem o usuário botreport.

set -euo pipefail

SERVICO=bot-report-diario
UNIDADE=/etc/systemd/system/$SERVICO.service

if [ "$(id -u)" -ne 0 ]; then
    echo "Erro: rode como root: sudo bash $0" >&2
    exit 1
fi

systemctl disable --now "$SERVICO" 2>/dev/null || echo "Serviço $SERVICO não estava habilitado/rodando."
if [ -f "$UNIDADE" ]; then
    rm -f -- "$UNIDADE"
    echo "Removido: $UNIDADE"
fi
systemctl daemon-reload
systemctl reset-failed "$SERVICO" 2>/dev/null || true
echo "Serviço removido. A pasta /opt/bot-report-diario (código, dados/ e .env) foi mantida."
