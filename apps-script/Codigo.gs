// Sincronização da programação: planilha (somente leitura) -> POST /api/programacao (PRD D1, D23, D24, D25).
// Usa as funções puras de Logica.gs (cole os dois arquivos no mesmo projeto do Apps Script).
// Propriedades do script (Configurações do projeto): PLANILHA_ID, ABA (opcional; padrão ABA_PADRAO), URL_API,
// SEGREDO, EMAIL_AVISO. A planilha só é lida: nenhum método de escrita é usado aqui.

var PROPRIEDADES_OBRIGATORIAS = ['PLANILHA_ID', 'URL_API', 'SEGREDO', 'EMAIL_AVISO'];
// Aba oficial da programação. A aba é sempre procurada pelo NOME (nunca a primeira aba): aba trocada, renomeada
// ou apagada vira FALHA_LEITURA com e-mail, sem nada enviado ao banco. A propriedade ABA sobrescreve o padrão.
var ABA_PADRAO = 'PROG_OBRA_EXPS';
// Status que o concluir pode devolver (contrato do PRD, tabela sincronizacoes).
var STATUS_CONCLUIR = ['ok', 'ok_com_erros', 'erro', 'incompleta', 'remocao_bloqueada'];
// Mensagem FIXA do catch geral: o texto da exceção pode trazer o ID da planilha ou outros valores.
var MSG_ERRO_INESPERADO = 'Erro inesperado durante a sincronização (dados da planilha fora do formato ' +
  'esperado ou resposta corrompida da API); ela pode não ter sido concluída.';
// Etapa em andamento em _executar (montagem, iniciar, lote N/M, concluir): só rótulos fixos, para o catch geral.
var _etapaAtual = 'montagem';

function _msgErroInesperado(etapa) {
  return MSG_ERRO_INESPERADO + ' Etapa: ' + etapa + '.';
}

// erros_lista válida: array cujos itens são objetos (não nulos, não arrays).
function _listaDeObjetos(v) {
  if (!Array.isArray(v)) return false;
  for (var i = 0; i < v.length; i++) {
    if (v[i] === null || typeof v[i] !== 'object' || Array.isArray(v[i])) return false;
  }
  return true;
}

// Lê as propriedades sem lançar: devolve as presentes e os NOMES das que faltam.
function _lerPropriedades() {
  var props = PropertiesService.getScriptProperties();
  var cfg = {};
  var faltando = [];
  PROPRIEDADES_OBRIGATORIAS.forEach(function (nome) {
    var v = props.getProperty(nome);
    if (v == null || String(v).trim() === '') faltando.push(nome);
    else cfg[nome] = String(v).trim();
  });
  var aba = props.getProperty('ABA');
  cfg.ABA = aba && String(aba).trim() !== '' ? String(aba).trim() : ABA_PADRAO;
  return { cfg: cfg, faltando: faltando };
}

function _mensagemFaltando(faltando) {
  return 'Propriedade do script ausente: ' + faltando.join(', ');
}

function _config() {
  var r = _lerPropriedades();
  if (r.faltando.length) throw new Error(_mensagemFaltando(r.faltando));
  return r.cfg;
}

function _falha(codigo, mensagem) {
  return { falhaEnvio: true, codigo: codigo, mensagem: mensagem };
}

// Lê a planilha (só leitura). Nunca lança: erro vira FALHA_LEITURA com mensagem genérica,
// sem o texto da exceção (que pode trazer o ID da planilha) nem valores de propriedades.
function _lerPlanilha(cfg) {
  var etapa = 'abrir';
  try {
    var planilha = SpreadsheetApp.openById(cfg.PLANILHA_ID);
    etapa = 'aba';
    var aba = planilha.getSheetByName(cfg.ABA);
    if (!aba) {
      // Só os nomes das abas (nunca o ID da planilha), para o responsável ver o que mudou.
      var nomes = planilha.getSheets().map(function (s) { return s.getName(); });
      return { falha: _falha('FALHA_LEITURA', abaNaoEncontrada(cfg.ABA, nomes)) };
    }
    etapa = 'ler';
    var fuso = planilha.getSpreadsheetTimeZone();
    var intervalo = aba.getDataRange();
    var valores = intervalo.getValues();
    var display = intervalo.getDisplayValues();
    return { fuso: fuso, valores: valores, display: display };
  } catch (e) {
    var msg = {
      abrir: 'Não foi possível abrir a planilha (confira a propriedade PLANILHA_ID e o acesso da conta).',
      aba: 'Não foi possível acessar a aba da planilha (confira a propriedade ABA).',
      ler: 'Erro ao ler os dados da planilha.'
    }[etapa];
    return { falha: _falha('FALHA_LEITURA', msg) };
  }
}

// Uma chamada à API. Nunca lança: qualquer falha (rede ou HTTP fora de 2xx) volta com falha preenchida.
function _chamarApi(cfg, corpo) {
  var resp;
  try {
    resp = UrlFetchApp.fetch(cfg.URL_API, {
      method: 'post',
      contentType: 'application/json',
      headers: { Authorization: 'Bearer ' + cfg.SEGREDO },
      payload: JSON.stringify(corpo),
      muteHttpExceptions: true
    });
  } catch (e) {
    return { falha: { falhaEnvio: true, codigo: 'FALHA_ENVIO', mensagem: 'Sem resposta da API (erro de rede).' } };
  }
  var http = resp.getResponseCode();
  var dados = null;
  try { dados = JSON.parse(resp.getContentText()); } catch (e2) { dados = null; }
  if (http >= 200 && http < 300 && dados && dados.ok === true) {
    return { dados: dados, http: http };
  }
  var codigoApi = dados && dados.codigo ? String(dados.codigo) : '';
  var msgApi = dados && dados.mensagem ? String(dados.mensagem) : '';
  return {
    http: http,
    falha: {
      falhaEnvio: true,
      // 5xx ou resposta sem corpo reconhecível: FALHA_ENVIO; demais: o código devolvido pela API.
      codigo: (http >= 500 || !codigoApi) ? 'FALHA_ENVIO' : codigoApi,
      mensagem: 'A API respondeu HTTP ' + http + (codigoApi ? ' (' + codigoApi + ')' : '') + (msgApi ? ': ' + msgApi : '') + '.'
    }
  };
}

function _enviarEmail(cfg, resultado) {
  var texto = textoEmail(resultado, '');
  MailApp.sendEmail(cfg.EMAIL_AVISO, texto.assunto, texto.corpo);
}

// Decide e envia o e-mail (D24) e grava a assinatura para não repetir o mesmo aviso a cada 3 h.
function _avisar(cfg, resultado) {
  var props = PropertiesService.getScriptProperties();
  var anterior = props.getProperty('ULTIMA_ASSINATURA_EMAIL') || '';
  var decisao = deveEnviarEmail(resultado, anterior);
  if (decisao.enviar) {
    try {
      _enviarEmail(cfg, resultado);
    } catch (e) {
      // MailApp falhou (ex.: cota diária): sem retry nesta execução. Loga só o código (a exceção pode
      // trazer o e-mail) e não grava a assinatura, para o aviso ser tentado de novo na próxima rodada.
      Logger.log('Falha ao enviar o e-mail de aviso (' + (resultado.codigo || resultado.status) + ').');
      return false;
    }
  }
  props.setProperty('ULTIMA_ASSINATURA_EMAIL', decisao.assinatura);
  return decisao.enviar;
}

function _executar(cfg) {
  _etapaAtual = 'montagem';
  var leitura = _lerPlanilha(cfg);
  if (leitura.falha) return leitura.falha;
  var formatar = function (d, tz, fmt) { return Utilities.formatDate(d, tz, fmt); };

  var cab = localizarCabecalho(leitura.display);
  var linhas = [];
  if (cab) linhas = montarLinhas(leitura.valores, leitura.display, cab, leitura.fuso, formatar).linhas;

  _etapaAtual = 'iniciar';
  var ini = _chamarApi(cfg, {
    acao: 'iniciar',
    cabecalho: cab ? cab.nomes : [],
    total_linhas: linhas.length,
    origem: 'apps-script'
  });
  if (ini.falha) return ini.falha;
  var id = ini.dados.id;
  if (!((typeof id === 'number' && isFinite(id)) || (typeof id === 'string' && id.trim() !== ''))) {
    return _falha('FALHA_ENVIO', 'A API respondeu ao iniciar sem o id da sincronização.');
  }

  var grupos = lotes(linhas, 500);
  var gravadas = 0;
  for (var i = 0; i < grupos.length; i++) {
    _etapaAtual = 'lote ' + (i + 1) + '/' + grupos.length;
    var lote = _chamarApi(cfg, { acao: 'lote', id: id, linhas: grupos[i] });
    if (lote.falha) return lote.falha;
    gravadas += Number(lote.dados.gravadas) || 0;
  }

  _etapaAtual = 'concluir';
  var fim = _chamarApi(cfg, { acao: 'concluir', id: id });
  if (fim.falha) return fim.falha;
  if (STATUS_CONCLUIR.indexOf(fim.dados.status) < 0) {
    return _falha('FALHA_ENVIO', 'A API respondeu ao concluir sem um status reconhecido.');
  }
  var lista = fim.dados.erros_lista;
  var exigeLista = fim.dados.status === 'ok_com_erros' || fim.dados.status === 'erro';
  if ((lista !== undefined && lista !== null && !_listaDeObjetos(lista)) || (exigeLista && !_listaDeObjetos(lista))) {
    // Resposta fora do formato: nada dela vai para log nem e-mail.
    return _falha('FALHA_ENVIO', 'A API respondeu ao concluir com a lista de erros fora do formato esperado.');
  }
  Logger.log('Sincronização: linhas=' + linhas.length + ' lotes=' + grupos.length + ' gravadas=' + gravadas +
    ' status=' + fim.dados.status + ' erros=' + Number(fim.dados.erros) + ' avisos=' + Number(fim.dados.avisos) +
    ' quarentena=' + Number(fim.dados.quarentena || 0));
  return fim.dados;
}

// Função do gatilho (a cada 3 h).
function sincronizar() {
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(10000)) {
    Logger.log('Sincronização ignorada: outra execução em andamento.');
    return null;
  }
  try {
    var props = _lerPropriedades();
    var cfg = props.cfg;
    if (props.faltando.length) {
      // Erro de configuração: avisa por e-mail se houver para onde mandar; a mensagem só tem NOMES.
      var msg = _mensagemFaltando(props.faltando);
      if (cfg.EMAIL_AVISO) {
        Logger.log('Falha: PROPRIEDADE_AUSENTE');
        _avisar(cfg, _falha('PROPRIEDADE_AUSENTE', msg + '.'));
      }
      throw new Error(msg);
    }
    var resultado;
    try {
      resultado = _executar(cfg);
    } catch (e) {
      // Catch geral (D24): qualquer exceção inesperada (dados fora do formato, resposta corrompida da
      // API...) vira falha com e-mail, em vez de o gatilho falhar em silêncio. Sem o texto da exceção.
      resultado = _falha('FALHA_ENVIO', _msgErroInesperado(_etapaAtual));
    }
    if (resultado.falhaEnvio) Logger.log('Falha: ' + resultado.codigo);
    var enviou = _avisar(cfg, resultado);
    Logger.log('E-mail de aviso enviado: ' + (enviou ? 'sim' : 'não'));
    return resultado;
  } finally {
    lock.releaseLock();
  }
}

// Conferência real do aviso: o banco recusa o cabeçalho 'TESTE' (CABECALHO_DIFERENTE) e nada é gravado.
function testarAvisoErro() {
  var cfg = _config();
  var r = _chamarApi(cfg, { acao: 'iniciar', cabecalho: ['TESTE'], total_linhas: 0, origem: 'teste' });
  var resultado = r.falha || { falhaEnvio: true, codigo: 'TESTE', mensagem: 'Teste do aviso: a API aceitou o cabeçalho de teste (inesperado).' };
  _enviarEmail(cfg, resultado);
  Logger.log('Teste de aviso enviado. codigo=' + resultado.codigo + ' http=' + (r.http || 'sem resposta'));
}

// Cria o gatilho de 3 em 3 horas (D25), removendo os de 'sincronizar' antes.
function instalarGatilho() {
  ScriptApp.getProjectTriggers().forEach(function (g) {
    if (g.getHandlerFunction() === 'sincronizar') ScriptApp.deleteTrigger(g);
  });
  ScriptApp.newTrigger('sincronizar').timeBased().everyHours(3).create();
  Logger.log('Gatilho criado: sincronizar a cada 3 horas.');
}
