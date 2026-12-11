# Bot de report diário (Telegram) — guia de instalação e uso

Este guia é para quem **não é programador**. Cada comando está num bloco de código: copie, cole e rode. Onde o comando muda entre Windows e Linux, há duas versões (PowerShell e bash).

Índice: 1 O que é · 2 Requisitos · 3 Criar o bot no BotFather · 4 Levar ao servidor · 5 Instalar no Windows · 6 Instalar no Linux · 7 Uso no dia a dia · 8 Testar variações · 9 Exportar · 10 Backup e restauração · 11 Atualizar · 12 Problemas comuns · 13 Dados pessoais e segurança

---

## 1. O que é

Um bot do Telegram que recebe o **report diário** das equipes de campo, por conversa, e guarda tudo num arquivo de banco de dados no próprio servidor. A pessoa pode fazer o report a qualquer hora, por comando, e **um por NOTA** (se houver duas NOTAs no dia, são dois reports).

Pontos importantes:

- É a **F8, experimental**: serve para testar a coleta em campo.
- **Não substitui** o report digitado no grupo (modelo fixo) **nem** as funções F3 e F6 do projeto.
- Os dados (nomes, matrículas, placas, mensagens) ficam **só no servidor**, na pasta `dados/`. Nada vai para a internet além das mensagens trocadas com o Telegram.
- Não precisa instalar nenhum pacote extra: usa só o Python.

---

## 2. Requisitos

- **Python 3.10 ou mais novo** (recomendado 3.12 ou mais novo).
  - No **Windows**, ao instalar de python.org, marque **"Add python.exe to PATH"** e instale **para todos os usuários** ("Install for all users"). O Python da Microsoft Store não serve para rodar como serviço (o instalador do serviço recusa).
  - No **Linux**, o serviço usa `/usr/bin/python3` (precisa ser 3.10 ou mais novo).
- **Saída para a internet por HTTPS (porta 443)** até `api.telegram.org`. Se a rede usa proxy, defina `HTTPS_PROXY` no `.env` ou nas variáveis do sistema (exemplo: `HTTPS_PROXY=http://proxy:3128`). O bot só envia e recebe pelo Telegram: não precisa de IP fixo nem de porta aberta de entrada.
- **Servidor sempre ligado.** Se o servidor estiver desligado, ninguém consegue fazer report e os lembretes não saem.

Conferir a versão do Python:

PowerShell:
```powershell
python --version
```

bash:
```bash
python3 --version
```

---

## 3. Criar o bot no BotFather

1. No Telegram, abra uma conversa com **@BotFather**.
2. Envie `/newbot`.
3. Informe o **nome** (aparece na conversa) e depois o **@username**, que precisa terminar em `bot` (exemplo: `elinsa_report_bot`).
4. O BotFather responde com o **token** (parece com `123456:ABC...`). **O token é uma senha**: guarde-o e não o envie a ninguém.

Atenção:

- Use um bot **NOVO**, separado do bot da F3. Um mesmo token não aceita dois programas lendo mensagens, e um bot com *webhook* (como o da F3) não funciona com este programa. Se o token tiver webhook, o bot recusa iniciar e avisa (ver seção 12).
- **Não precisa** colocar o bot em grupo: ele só conversa em chat privado.

---

## 4. Levar ao servidor

Onde o código está (o computador de origem), abra o terminal dentro da pasta `bot-report-diario` e gere o pacote. Ele **nunca** inclui `.env`, `dados/`, backups nem CSV.

Para copiar direto para um pendrive (aqui, a unidade `E:`), vira a pasta `E:\bot-report-diario`:

PowerShell:
```powershell
python empacotar.py --pasta E:\
```

bash:
```bash
python3 empacotar.py --pasta /media/pendrive
```

Para gerar um arquivo zip (`dist/bot-report-diario_AAAA-MM-DD.zip`):

```bash
python empacotar.py --zip
```

(Sem nenhuma opção, o comportamento é o mesmo do `--zip`.) O `--pasta` recusa um destino que já tenha `.env` ou `dados/` (instalação existente), para não sobrescrever nada.

**Instalação offline.** A pasta **não tem dependências**: só precisa do Python. Se o servidor não tem internet para baixar o Python, baixe o instalador em python.org em outro computador e leve no pendrive junto com o pacote.

### Se um dia houver dependências (wheelhouse)

Hoje `requirements.txt` não lista nenhum pacote, então esta parte **não é necessária**. Se no futuro houver pacotes, prepare-os numa máquina **com internet, do mesmo sistema e da mesma versão do Python** do servidor:

```bash
python -m pip download -r requirements.txt -d wheelhouse
```

Empacote incluindo a pasta `wheelhouse`:

```bash
python empacotar.py --pasta E:\ --com-wheelhouse
```

E, no servidor (sem internet), instale a partir dela:

```bash
python -m pip install --no-index --find-links wheelhouse -r requirements.txt
```

---

## 5. Instalar no Windows

Os passos abaixo valem para um servidor Windows. O bot roda como uma **tarefa do Agendador de Tarefas**, que inicia sozinha quando o servidor liga (sem precisar de logon).

1. **Copie a pasta** `bot-report-diario` para `C:\bot-report-diario` (do pendrive, ou extraia o zip de modo que o resultado seja essa pasta).

2. **Crie o `.env`** a partir do exemplo e preencha. Abra o PowerShell:

   ```powershell
   cd C:\bot-report-diario
   Copy-Item .env.exemplo .env
   notepad .env
   ```

   Preencha pelo menos:
   - `TELEGRAM_TOKEN=` com o token do BotFather;
   - `ADMIN_IDS=` com o ID numérico do Telegram do administrador (vários IDs separados por vírgula).

   *Como descobrir o ID do administrador:* com o `.env` de teste (token preenchido e, em `ADMIN_IDS`, qualquer número provisório, como `1`), rode `python bot_report.py` numa janela, e peça à pessoa para mandar qualquer mensagem ao bot. Como ela ainda não está autorizada, o bot responde "Você ainda não está autorizado. Seu ID é …" (o comando `/meuid` também mostra o ID). Pare o bot com Ctrl+C, coloque o ID real em `ADMIN_IDS` e salve. (Outra forma: o administrador já cadastrado recebe do bot um "Pedido de acesso" com o ID de quem escreveu.)

3. **Rode os testes** (não usam a internet):

   ```powershell
   python testar.py
   ```

   No final deve aparecer `OK`.

4. **Confira a configuração** (sem rede) e depois a **conexão com o Telegram**:

   ```powershell
   python bot_report.py --verificar
   python verificar_conexao.py
   ```

   `--verificar` mostra um resumo (modo, horários, quantidade de campos, administradores) e termina com "Configuração OK." O `verificar_conexao.py` mostra o nome do bot e manda uma mensagem de teste a cada administrador. **Cada administrador precisa ter mandado `/start` ao bot antes**, senão aparece o aviso de que o administrador ainda não enviou `/start`.

5. **Instale o serviço.** Abra o **PowerShell como administrador** (botão direito > "Executar como administrador"):

   ```powershell
   cd C:\bot-report-diario
   powershell -ExecutionPolicy Bypass -File servico\windows\instalar_servico.ps1
   ```

   O script confere o Python, confere a configuração (se falhar, não instala nada), registra a tarefa **BotReportDiario** (inicia no boot e uma verificação a cada 5 minutos que religa o bot se ele tiver parado) e a inicia. Opções, se precisar: `-Python C:\caminho\python.exe` (informar o Python), `-Usuario` (conta que roda a tarefa; padrão `SYSTEM`) e `-Nome` (nome da tarefa; padrão `BotReportDiario`).

6. **Confira no Agendador de Tarefas** (programa "Agendador de Tarefas"): a tarefa `BotReportDiario` deve estar **Em execução**. Também dá para ver pelo PowerShell:

   ```powershell
   Get-ScheduledTask -TaskName BotReportDiario
   ```

7. **Reinicie o servidor e teste:** depois de ligar de novo, a tarefa deve voltar a "Em execução" sozinha. Mande `/meuid` ao bot pelo Telegram: ele deve responder "Seu ID é …".

Para remover a tarefa (não apaga a pasta, `dados/` nem `.env`):

```powershell
powershell -ExecutionPolicy Bypass -File servico\windows\remover_servico.ps1
```

Para rodar à mão numa janela, só para teste (Ctrl+C para parar): `servico\windows\iniciar_bot.cmd`.

---

## 6. Instalar no Linux

Serve para servidores com systemd (Ubuntu, Debian etc.).

1. Instale o Python, se ainda não tiver:

   ```bash
   sudo apt install python3
   ```

   (Em outras distribuições, use o gerenciador de pacotes equivalente.)

2. **Copie a pasta** para `/opt/bot-report-diario`. Exemplo, a partir do zip ou do pendrive:

   ```bash
   sudo unzip bot-report-diario_AAAA-MM-DD.zip -d /opt
   ```

   ```bash
   sudo cp -r /media/pendrive/bot-report-diario /opt/
   ```

   (Use um dos dois, conforme o caso.) O instalador também aceita rodar de outra pasta: ele copia para `/opt/bot-report-diario` e **nunca sobrescreve** um `.env`, `dados/` ou `backups/` que já existam lá. Mesmo assim, o `.env` **precisa existir em `/opt/bot-report-diario`** antes de instalar.

3. **Crie o `.env`** e preencha `TELEGRAM_TOKEN` e `ADMIN_IDS` (como no passo 2 da seção 5):

   ```bash
   cd /opt/bot-report-diario
   sudo cp .env.exemplo .env
   sudo nano .env
   ```

4. **Rode os testes e confira a conexão:**

   ```bash
   cd /opt/bot-report-diario
   python3 testar.py
   python3 bot_report.py --verificar
   python3 verificar_conexao.py
   ```

   (Se der "permissão negada" ao ler o `.env`, rode com `sudo`. Isso vale só **antes** de instalar o serviço: o instalador devolve a pasta ao usuário `botreport`. Depois da instalação, nunca rode `sudo python3 ...` dentro de `/opt/bot-report-diario`; use `sudo -u botreport python3 ...`, como explicado abaixo.)

5. **Instale o serviço:**

   ```bash
   sudo bash servico/linux/instalar_servico.sh
   ```

   Use `sudo bash ...` mesmo (e não `./instalar_servico.sh`): o arquivo não vem marcado como executável. O script cria o usuário de sistema `botreport`, deixa o `.env` legível só pelo dono, confere o Python e a configuração (se falhar, não instala), registra o serviço `bot-report-diario`, ativa no boot e inicia.

   > **Cuidado:** não edite os arquivos `.sh` no Bloco de Notas do Windows. Eles precisam ter fim de linha do tipo Linux (LF); se forem salvos com fim de linha do Windows (CRLF), o script falha no servidor.

6. **Confira o estado e o log:**

   ```bash
   systemctl status bot-report-diario
   journalctl -u bot-report-diario
   ```

   Para acompanhar ao vivo: `journalctl -u bot-report-diario -f`. O arquivo de log também fica em `/opt/bot-report-diario/dados/logs/bot.log`.

7. Teste: mande `/meuid` ao bot pelo Telegram.

Para remover o serviço (não apaga `/opt/bot-report-diario`, `dados/`, `.env` nem o usuário `botreport`):

```bash
sudo bash servico/linux/remover_servico.sh
```

---

## 7. Uso no dia a dia

O report pode ser feito **a qualquer hora**, por comando, e **um por NOTA**.

**Antes de tudo:** cada pessoa precisa mandar `/start` ao bot **uma vez**. Sem isso o Telegram não deixa o bot escrever para ela (e ela não recebe lembretes). Quem ainda não foi autorizado recebe a mensagem com o próprio ID e o administrador recebe um "Pedido de acesso"; o administrador libera com `/autorizar <id>`.

### Comandos do usuário

| Comando | O que faz |
|---|---|
| `/report` ou `/novo` | Começa um report, **campo a campo** (o bot pergunta um por vez). |
| `/formulario` | Começa um report em **formulário único**: o bot manda um modelo, a pessoa copia, preenche depois dos dois-pontos e envia de volta. |
| `pular` | Dentro das perguntas, deixa o campo em branco (também vale `/pular` ou `-`). |
| `/voltar` | Volta ao campo anterior. |
| `/cancelar` | Desiste do report em andamento (nada é gravado). |
| `/corrigir` | Corrige um report enviado hoje. Se houver só um, ele já abre para conferência; se houver mais de um, o bot lista (`1. NOTA 111 — 09:02`, `2. sem NOTA — 09:30`…) e a pessoa envia o número do que quer corrigir (ou `/cancelar`). |
| `/meuid` | Mostra o ID do Telegram da pessoa. |
| `/ajuda` | Lista os comandos. |

**Expiração:** um report em andamento sem nenhuma resposta há mais de **12 horas** é descartado na próxima mensagem da pessoa (o bot avisa "Seu report em andamento expirou…" e trata a mensagem como nova). O lembrete diário também ignora essa sessão parada.

**Piloto e administrador:** enquanto `PILOTO=sim`, os IDs em `ADMIN_IDS` também podem iniciar e corrigir reports como usuários. Ao terminar o piloto, mude para `PILOTO=não` e reinicie o bot; os administradores continuam podendo usar `/autorizar`, `/remover`, `/usuarios` e `/exportar`, mas não iniciam ou continuam reports.

Os nomes dos comandos de início (`report`, `novo`, `formulario`) podem ser trocados em `campos.json`, na seção `comandos` (ver seção 8). Se o `MODO` do `.env` permitir só um jeito de responder (só `perguntas` ou só `formulario`), o outro comando abre o jeito permitido.

### Comandos do administrador

(Só para os IDs em `ADMIN_IDS`.)

| Comando | O que faz |
|---|---|
| `/autorizar <id>` | Libera uma pessoa (o bot avisa a pessoa). |
| `/remover <id>` | Tira a autorização. |
| `/usuarios` | Lista as pessoas cadastradas, se estão autorizadas e a data do último report. |
| `/exportar` | Manda por Telegram o CSV dos reports do mês até hoje. Também aceita um período: `/exportar AAAA-MM-DD AAAA-MM-DD`. |

### Lembrete

- O lembrete sai às **`LEMBRETE_HORA`** (padrão `18:00`), nos dias de **`LEMBRETE_DIAS`** (padrão `seg,ter,qua,qui,sex,sab`), e **só para quem ainda não fez report naquele dia** (e não está no meio de um).
- Depois de **`LEMBRETE_ATE`** (padrão `22:00`) o bot não envia mais lembrete.
- Opcionalmente, **`LEMBRETE_REPETIR`** (por exemplo `20:00`, entre `LEMBRETE_HORA` e `LEMBRETE_ATE`) envia um segundo lembrete. Vazio = desligado.
- Os horários seguem o fuso `FUSO` (padrão `America/Belem`).

---

## 8. Testar variações

Para testar formas diferentes de coletar o report, **sem mexer em programa**:

**No `.env`:**

- `MODO` = `perguntas`, `formulario` ou `ambos` (padrão `ambos`).
- `LEMBRETE_HORA`, `LEMBRETE_ATE`, `LEMBRETE_REPETIR`, `LEMBRETE_DIAS` (horários e dias do lembrete).

**No `campos.json`:**

- a **ordem** dos campos, os **rótulos**, as **perguntas**, os **apelidos** aceitos, o **ativo** (ligar/desligar um campo);
- os **textos das mensagens** (seção `mensagens`: lembrete, repetição, início, "enviado");
- os **nomes dos comandos** de início (seção `comandos`).

**Sempre que mudar o `.env` ou o `campos.json`:**

1. Troque o valor de **`versao`** no começo do `campos.json` (por exemplo, de `2026-12-09-a` para `2026-12-10-a`). Assim cada report guarda com qual versão foi feito. O CSV tem a coluna **`campos_versao`** com essa informação.
2. **Reinicie o serviço** (o bot só lê os arquivos ao iniciar). Quem estiver com um report em andamento quando a `versao` mudar tem o report descartado: o bot avisa "O formulário foi atualizado..." e a pessoa precisa enviar `/report` de novo. Prefira trocar a versão fora do horário de uso.
3. Confira antes de reiniciar: `python bot_report.py --verificar` (PowerShell) ou `python3 bot_report.py --verificar` (bash) deve terminar com "Configuração OK."

Reiniciar o serviço:

PowerShell (como administrador):
```powershell
Stop-ScheduledTask -TaskName BotReportDiario
Start-ScheduledTask -TaskName BotReportDiario
```

bash:
```bash
sudo systemctl restart bot-report-diario
```

---

## 9. Exportar

Gera um arquivo CSV (separador `;`) com os reports de um período. Dentro da pasta do bot:

```powershell
python exportar.py --de 2026-12-01 --ate 2026-12-31
```

```bash
sudo -u botreport python3 exportar.py --de 2026-12-01 --ate 2026-12-31
```

No Linux, com o serviço instalado, rode como o usuário **`botreport`** (`sudo -u botreport`), e não com `sudo python3` (que seria root): o que for criado em `dados/` (CSV, banco, logs) ficaria com dono root e o serviço, que roda como `botreport`, deixaria de conseguir gravar ali.

O arquivo é gravado em `dados/exportacoes/` (exemplo: `reports_2026-12-01_2026-12-31.csv`) e o caminho aparece na tela. **Abra com duplo clique no Excel.**

Opções:

- `--de AAAA-MM-DD` e `--ate AAAA-MM-DD`: período (datas no formato ano-mês-dia). Sem elas: do dia 1 do mês atual até hoje.
- `--todas-versoes`: inclui também as versões antigas de reports corrigidos (por padrão só entra a versão vigente).
- `--mensagens`: exporta as mensagens recebidas, em vez dos reports.
- `--env CAMINHO`: usa outro arquivo `.env`.

Pelo Telegram, o administrador usa `/exportar` (ver seção 7).

---

## 10. Backup e restauração

**Automático:** todo dia, a partir das **`BACKUP_HORA`** (padrão `23:30`), o bot faz uma cópia do banco na pasta **`BACKUP_DIR`** (padrão `dados/backups`), com nome do tipo `relatorios_AAAA-MM-DD_HHMM.sqlite3`. Cópias mais velhas que **`BACKUP_MANTER_DIAS`** (padrão `30`) são apagadas.

**Manual**, a qualquer momento:

```powershell
python backup.py
```

```bash
sudo -u botreport python3 backup.py
```

(No Linux use `sudo -u botreport`, nunca `sudo python3`: os arquivos de `dados/` precisam continuar sendo do usuário `botreport`, senão o serviço não consegue gravar neles.)

(Opção: `--env CAMINHO`.) O comando mostra o arquivo criado.

**Recomendação:** copie a pasta `BACKUP_DIR` regularmente para **outro disco** (ou outro computador): um backup no mesmo disco não protege contra defeito do disco.

### Restaurar um backup

O banco de dados é o arquivo **`dados/relatorios.sqlite3`**. Para restaurar:

1. **Pare o serviço.**
2. Copie o backup escolhido **sobre** `dados/relatorios.sqlite3`. Se existirem na pasta `dados/` os arquivos `relatorios.sqlite3-wal` e `relatorios.sqlite3-shm`, apague-os também (ficam de uma sessão anterior e não devem ser misturados com o backup restaurado).
3. **Inicie o serviço.**

Windows (PowerShell como administrador; `Disable` impede que o "vigia" de 5 minutos religue o bot enquanto você copia):

```powershell
Disable-ScheduledTask -TaskName BotReportDiario
Stop-ScheduledTask -TaskName BotReportDiario
Copy-Item C:\bot-report-diario\dados\backups\relatorios_AAAA-MM-DD_HHMM.sqlite3 C:\bot-report-diario\dados\relatorios.sqlite3 -Force
Remove-Item C:\bot-report-diario\dados\relatorios.sqlite3-wal, C:\bot-report-diario\dados\relatorios.sqlite3-shm -ErrorAction SilentlyContinue
Enable-ScheduledTask -TaskName BotReportDiario
Start-ScheduledTask -TaskName BotReportDiario
```

Linux:

```bash
sudo systemctl stop bot-report-diario
sudo cp /opt/bot-report-diario/dados/backups/relatorios_AAAA-MM-DD_HHMM.sqlite3 /opt/bot-report-diario/dados/relatorios.sqlite3
sudo rm -f /opt/bot-report-diario/dados/relatorios.sqlite3-wal /opt/bot-report-diario/dados/relatorios.sqlite3-shm
sudo chown botreport: /opt/bot-report-diario/dados/relatorios.sqlite3
sudo systemctl start bot-report-diario
```

(Troque `AAAA-MM-DD_HHMM` pelo nome real do arquivo de backup.)

---

## 11. Atualizar para uma nova versão

**Nunca apague o `.env` nem a pasta `dados/`.**

### Windows

1. Pare a tarefa:

   ```powershell
   Disable-ScheduledTask -TaskName BotReportDiario
   Stop-ScheduledTask -TaskName BotReportDiario
   ```

2. Substitua os arquivos da pasta `C:\bot-report-diario` pelos da nova versão, **sem sobrescrever `.env` e `dados\`** (o pacote da seção 4 já não os inclui). **Atenção ao `campos.json`:** o do pacote novo sobrescreveria o seu. Se você o editou, guarde uma cópia antes e, depois de copiar, compare os dois e reaplique suas mudanças (lembre de trocar a `versao`).
3. Rode os testes e a verificação:

   ```powershell
   cd C:\bot-report-diario
   python testar.py
   python bot_report.py --verificar
   ```

4. Inicie de novo:

   ```powershell
   Enable-ScheduledTask -TaskName BotReportDiario
   Start-ScheduledTask -TaskName BotReportDiario
   ```

### Linux

1. Extraia a nova versão numa pasta qualquer (por exemplo, `/tmp/novo`), rode `python3 testar.py` dentro dela e então, ainda de dentro dela:

   ```bash
   sudo bash servico/linux/instalar_servico.sh
   ```

   O instalador copia o código novo para `/opt/bot-report-diario` **sem sobrescrever** `.env`, `dados/`, `backups/` e `campos.json`, confere a configuração e reinicia o serviço. Se já existir um `campos.json` no destino, ele é mantido e o do pacote é salvo ao lado como `campos.json.novo` (o instalador imprime "mantido: campos.json (o do pacote foi salvo como campos.json.novo)"): compare os dois, passe para o `campos.json` o que for novo, troque a `versao` e reinicie o serviço. (Observação: ele só copia por cima; arquivos que deixaram de existir na versão nova não são apagados.)

2. Confira:

   ```bash
   systemctl status bot-report-diario
   ```

---

## 12. Problemas comuns

**Primeiro passo sempre:** olhe o log, em `dados/logs/bot.log` (dentro da pasta do bot). Os 50 últimos registros:

PowerShell:
```powershell
Get-Content C:\bot-report-diario\dados\logs\bot.log -Tail 50
```

bash:
```bash
tail -n 50 /opt/bot-report-diario/dados/logs/bot.log
```

### O bot não responde

Confira, nesta ordem:

1. **Serviço parado.** Windows: `Get-ScheduledTask -TaskName BotReportDiario` (deve estar `Running`). Linux: `systemctl status bot-report-diario`.
2. **Token errado.** O log mostra "O Telegram recusou o token (erro 401). Confira TELEGRAM_TOKEN." Corrija o `.env` e reinicie.
3. **Sem internet ou proxy.** O log mostra falhas de rede e novas tentativas. Teste com `python verificar_conexao.py` (Windows) ou `python3 verificar_conexao.py` (Linux): se aparecer "Sem acesso a api.telegram.org. Verifique internet, firewall ou proxy (HTTPS_PROXY).", libere a porta 443 para `api.telegram.org` ou configure `HTTPS_PROXY`.
4. **Configuração inválida.** `python bot_report.py --verificar` lista todos os problemas do `.env`/`campos.json`.

Códigos de saída do `bot_report.py`: `0` ok, `1` erro de configuração (ou token recusado), `2` token com webhook, `3` já rodando.

- **Linux:** com os códigos `1`, `2` e `3` o systemd **não** tenta reiniciar o serviço (reiniciar não resolveria). Depois de corrigir a causa, rode `sudo systemctl restart bot-report-diario`.
- **Windows:** com esses mesmos erros, o vigia da tarefa relança o bot a cada 5 minutos e ele encerra de novo, até a causa ser corrigida (é esperado; veja o log).

### "Outra instância do bot está rodando com este token" (erro 409)

Aparece no log quando **outro programa** (outro servidor, outro computador, ou o bot da F3) está lendo as mensagens do mesmo token. Só um programa pode fazer isso por token. Desligue o outro, ou use um token próprio para este bot (seção 3). O bot espera 60 segundos e tenta de novo.

Se, ao rodar `python bot_report.py` à mão, aparecer **"O bot já está rodando nesta pasta."** (código 3), o serviço já está ligado: não precisa rodar de novo.

### "Este token tem webhook configurado…"

A mensagem completa é: "Este token tem webhook configurado (provável uso pela F3). Use um bot separado para o report diário." O token pertence a um bot que já usa webhook, e webhook impede a leitura das mensagens por este programa. Crie um **bot novo** no BotFather (seção 3). O `verificar_conexao.py` também avisa ("ATENÇÃO: este token tem webhook…"). O programa **nunca** apaga o webhook sozinho.

### A pessoa não recebe o lembrete

O lembrete **não** é enviado quando:

- a pessoa **já fez report hoje** ou está **no meio de um** (sessão aberta hoje);
- a pessoa **nunca mandou `/start`** ao bot, ou **bloqueou o bot** (o Telegram recusa; o log registra "bloqueou o bot ou não iniciou a conversa (403)");
- a pessoa **não está autorizada** (`/usuarios` mostra quem está);
- o dia da semana **não está em `LEMBRETE_DIAS`**;
- já passou de `LEMBRETE_ATE`, ou ainda não chegou `LEMBRETE_HORA`.

### O horário está errado

Confira `FUSO` no `.env` (padrão `America/Belem`). Todos os horários de lembrete e de backup, e as datas dos reports, seguem esse fuso, não o do servidor. Depois de mudar, reinicie o serviço.

---

## 13. Dados pessoais e segurança

- **Nomes, matrículas e placas** dos reports ficam em `dados/` (banco, logs, exportações) e **nos backups**. Restrinja o acesso a essa pasta a quem realmente precisa (permissões do Windows ou do Linux).
- O **`.env` é uma senha**: quem o abre pode controlar o bot. No Linux, o instalador deixa o `.env` legível só pelo dono. O token **não** é escrito no log.
- **Nunca envie** o `.env`, a pasta `dados/` ou arquivos CSV para o git, para grupos ou por e-mail. (O pacote do `empacotar.py` já deixa esses itens de fora.)
- Se o token vazar, no BotFather use `/revoke` para gerar um novo, atualize o `.env` e reinicie o serviço.
