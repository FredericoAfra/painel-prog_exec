@echo off
rem Roda o bot de report diario manualmente, nesta janela (Ctrl+C para parar).
rem Use para teste; no servidor, prefira o Agendador (instalar_servico.ps1).
rem Se a tarefa agendada estiver rodando, este sai com codigo 3 (ja rodando).
rem Codigos de saida: 0 ok, 1 erro de configuracao, 2 token com webhook, 3 ja rodando.
setlocal
cd /d "%~dp0..\.." || exit /b 1
python bot_report.py %*
set CODIGO=%ERRORLEVEL%
echo.
echo Bot encerrado (codigo %CODIGO%).
pause
exit /b %CODIGO%
