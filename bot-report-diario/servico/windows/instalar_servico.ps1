#Requires -Version 5.1
#Requires -RunAsAdministrator
<#
.SYNOPSIS
    Instala o bot de report diário como tarefa do Agendador de Tarefas do Windows,
    iniciada no boot do servidor, sem precisar de logon.

.DESCRIPTION
    AVISO: com -Usuario SYSTEM (padrão), o Python precisa estar instalado
    "para todos os usuários" (Install for all users), em C:\Program Files\Python3xx.
    O python.exe da Microsoft Store (pasta WindowsApps) não funciona como SYSTEM.

    Executar em um PowerShell aberto como administrador, a partir de qualquer pasta:
        powershell -ExecutionPolicy Bypass -File .\servico\windows\instalar_servico.ps1

    O que faz:
      1. acha o python.exe e confere versão >= 3.10;
      2. roda "python bot_report.py --verificar" e aborta se não sair com 0;
      3. registra (ou substitui) a tarefa: gatilho no boot + verificação a cada
         5 minutos (se o bot tiver parado, inicia de novo; se estiver rodando, a
         nova instância é ignorada), sem limite de tempo, reinício em falha;
      4. inicia a tarefa e mostra o estado.

    Não apaga nem altera dados\ nem .env. Para remover: remover_servico.ps1.

.PARAMETER Python
    Caminho do python.exe. Padrão: o do "py -3"; se não houver, o "python" do PATH.

.PARAMETER Usuario
    Conta que roda a tarefa. Padrão: SYSTEM. Outra conta (ex.: SERVIDOR\botreport)
    pede a senha; a conta precisa do direito "Fazer logon como trabalho em lotes".

.PARAMETER Nome
    Nome da tarefa no Agendador. Padrão: BotReportDiario.

.NOTES
    Códigos de saída do bot: 0 ok, 1 erro de configuração, 2 token com webhook,
    3 já rodando. Com 1 ou 2 o bot volta a ser iniciado a cada 5 minutos e sai de
    novo: inofensivo, mas veja o log em dados\logs\bot.log e corrija a causa.
#>
[CmdletBinding()]
param(
    [string]$Python = '',
    [string]$Usuario = 'SYSTEM',
    [string]$Nome = 'BotReportDiario'
)

$ErrorActionPreference = 'Stop'

function Get-PythonPadrao {
    # Roda comandos nativos sem que a saída de erro (stderr) vire exceção no PS 5.1.
    $anterior = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $achado = ''
    try {
        if (Get-Command py -ErrorAction SilentlyContinue) {
            $saida = & py -3 -c "import sys;print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $saida) {
                $achado = ([string]($saida | Select-Object -First 1)).Trim()
            }
        }
        if (-not $achado) {
            $cmd = Get-Command python -ErrorAction SilentlyContinue
            if ($cmd) { $achado = $cmd.Source }
        }
    }
    finally {
        $ErrorActionPreference = $anterior
    }
    return $achado
}

# --- pasta do bot: dois níveis acima deste script ---------------------------------
$Pasta = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Script = Join-Path $Pasta 'bot_report.py'
if (-not (Test-Path -LiteralPath $Script)) {
    throw "Não achei bot_report.py em '$Pasta'. Rode este script de dentro de servico\windows da pasta do bot."
}
if (-not (Test-Path -LiteralPath (Join-Path $Pasta '.env'))) {
    throw "Falta o arquivo .env em '$Pasta'. Copie .env.exemplo para .env e preencha antes de instalar."
}
Write-Host "Pasta do bot: $Pasta"

# --- python ----------------------------------------------------------------------
if (-not $Python) { $Python = Get-PythonPadrao }
if (-not $Python) {
    throw 'Python não encontrado. Instale o Python 3.10+ "para todos os usuários" ou informe -Python C:\caminho\python.exe.'
}
if (-not (Test-Path -LiteralPath $Python)) {
    throw "Python não encontrado em '$Python'."
}
$Python = (Resolve-Path -LiteralPath $Python).Path
if ($Python -like '*\WindowsApps\*') {
    throw "'$Python' é o atalho da Microsoft Store, que não roda como serviço. Instale o Python de python.org (para todos os usuários) e informe -Python."
}
if (($Usuario -eq 'SYSTEM') -and ($Python -like "$env:SystemDrive\Users\*")) {
    Write-Warning "O Python está numa pasta de usuário ($Python). Com SYSTEM, prefira uma instalação 'para todos os usuários' (C:\Program Files)."
}
Write-Host "Python: $Python"

$ErrorActionPreference = 'Continue'
& $Python -c "import sys;sys.exit(0 if sys.version_info >= (3, 10) else 1)"
$codigoVersao = $LASTEXITCODE
$versao = & $Python -c "import sys;print('%d.%d.%d' % sys.version_info[:3])"
$ErrorActionPreference = 'Stop'
if ($codigoVersao -ne 0) {
    throw "Python $versao é antigo: o bot precisa de 3.10 ou mais novo."
}
Write-Host "Versão do Python: $versao"

# --- verificação da configuração (sem rede) ----------------------------------------
Write-Host ''
Write-Host 'Conferindo a configuração (bot_report.py --verificar)...'
Push-Location -LiteralPath $Pasta
try {
    $ErrorActionPreference = 'Continue'
    & $Python $Script --verificar
    $codigoVerificar = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
}
finally {
    Pop-Location
}
if ($codigoVerificar -ne 0) {
    throw "A verificação falhou (código $codigoVerificar). Corrija o .env/campos.json e rode de novo. Nada foi instalado."
}

# --- tarefa ----------------------------------------------------------------------
$acao = New-ScheduledTaskAction -Execute $Python -Argument ('"' + $Script + '"') -WorkingDirectory $Pasta
$gatilhoBoot = New-ScheduledTaskTrigger -AtStartup
# Vigia: o "reiniciar em caso de falha" do Agendador não cobre todo encerramento do
# processo; a cada 5 minutos a tarefa é disparada e, com IgnoreNew, nada acontece se
# o bot já estiver rodando. Sem -RepetitionDuration = repete indefinidamente.
$gatilhoVigia = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)
$config = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 999 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries
$descricao = 'Bot de report diário (Telegram). Pasta: ' + $Pasta

$existente = Get-ScheduledTask -TaskName $Nome -ErrorAction SilentlyContinue
if ($existente) {
    Write-Host "A tarefa '$Nome' já existe: parando e substituindo (dados e .env não são tocados)."
    Stop-ScheduledTask -TaskName $Nome
}

$parametros = @{
    TaskName    = $Nome
    Description = $descricao
    Action      = $acao
    Trigger     = @($gatilhoBoot, $gatilhoVigia)
    Settings    = $config
    Force       = $true
}
if ($Usuario -eq 'SYSTEM') {
    $parametros['Principal'] = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
}
else {
    $cred = Get-Credential -UserName $Usuario -Message "Senha da conta '$Usuario' que vai rodar o bot"
    if (-not $cred) { throw 'Instalação cancelada: senha não informada.' }
    $parametros['User'] = $cred.UserName
    $parametros['Password'] = $cred.GetNetworkCredential().Password
    $parametros['RunLevel'] = 'Highest'
}
Register-ScheduledTask @parametros | Out-Null
$parametros = $null
Write-Host "Tarefa '$Nome' registrada (conta: $Usuario)."

Start-ScheduledTask -TaskName $Nome
Start-Sleep -Seconds 5
$tarefa = Get-ScheduledTask -TaskName $Nome
$info = Get-ScheduledTaskInfo -TaskName $Nome
Write-Host ''
Write-Host ('Estado: ' + $tarefa.State + '   (esperado: Running)')
Write-Host ('Último resultado: ' + $info.LastTaskResult + '   (267009 = em execução)')
Write-Host ('Log do bot: ' + (Join-Path $Pasta 'dados\logs\bot.log'))
Write-Host 'Teste: mande /meuid ao bot pelo Telegram. Para remover: remover_servico.ps1.'
