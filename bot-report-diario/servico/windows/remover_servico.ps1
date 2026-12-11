#Requires -Version 5.1
#Requires -RunAsAdministrator
<#
.SYNOPSIS
    Para e remove a tarefa do bot de report diário do Agendador de Tarefas.

.DESCRIPTION
    Só remove a tarefa. NÃO apaga a pasta do bot, dados\ (banco, logs, backups)
    nem o .env. Para reinstalar: instalar_servico.ps1.

    Executar em um PowerShell aberto como administrador:
        powershell -ExecutionPolicy Bypass -File .\servico\windows\remover_servico.ps1
#>
[CmdletBinding()]
param(
    [string]$Nome = 'BotReportDiario'
)

$ErrorActionPreference = 'Stop'

$tarefa = Get-ScheduledTask -TaskName $Nome -ErrorAction SilentlyContinue
if (-not $tarefa) {
    Write-Host "A tarefa '$Nome' não existe. Nada a remover."
    exit 0
}

Write-Host "Parando a tarefa '$Nome' (estado atual: $($tarefa.State))..."
Stop-ScheduledTask -TaskName $Nome
Unregister-ScheduledTask -TaskName $Nome -Confirm:$false
Write-Host "Tarefa '$Nome' removida. A pasta do bot, dados\ e .env foram mantidos."
