// Lógica pura da sincronização da programação (PRD D15, D24, D25).
// Sem nenhuma API do Google: roda no Apps Script e em Node (testes via vm).
// As chamadas ao Google (planilha, rede, e-mail, propriedades) ficam no Codigo.gs.

var COLUNAS_ESPERADAS = ['DATA', 'SEMANA', 'NOTA', 'STATUS', 'POSTE', 'INTERVENÇAO', 'PEP',
  'DESCRIÇÃO', 'LOCALIDADE', 'EQUIPE', 'CLIENTES ATENDIDOS', 'OBSERVAÇÃO'];

function _norm(c) {
  return String(c == null ? '' : c).trim().toUpperCase();
}

// Procura o cabeçalho nas 10 primeiras linhas (a primeira com DATA, NOTA e EQUIPE).
function localizarCabecalho(display) {
  var max = Math.min(10, display.length);
  for (var i = 0; i < max; i++) {
    var norm = display[i].map(_norm);
    if (norm.indexOf('DATA') >= 0 && norm.indexOf('NOTA') >= 0 && norm.indexOf('EQUIPE') >= 0) {
      var nomes = display[i].map(function (c) { return String(c == null ? '' : c).trim(); });
      while (nomes.length && nomes[nomes.length - 1] === '') nomes.pop();
      return { linhaIndice: i, nomes: nomes };
    }
  }
  return null;
}

// Mensagem da FALHA_LEITURA quando a aba não existe: o nome procurado e as abas que existem (até 30).
function abaNaoEncontrada(procurada, existentes) {
  existentes = existentes || [];
  var lista = existentes.slice(0, 30).map(function (n) { return '"' + String(n) + '"'; }).join(', ');
  if (existentes.length > 30) lista += ' e mais ' + (existentes.length - 30);
  return 'Aba "' + procurada + '" não encontrada na planilha. Abas existentes: ' + (lista || 'nenhuma') +
    '. Confira o nome da aba ou a propriedade ABA (sem ela, a aba procurada é PROG_OBRA_EXPS). Nada foi enviado ao banco.';
}

function _pad2(n) {
  return (n < 10 ? '0' : '') + n;
}

// Converte o valor da célula DATA em 'AAAA-MM-DD'; o que não reconhece volta como texto
// (o banco acusa DATA_INVALIDA).
function dataIso(valor, fuso, formatar) {
  if (Object.prototype.toString.call(valor) === '[object Date]') {
    return formatar(valor, fuso, 'yyyy-MM-dd');
  }
  var s = String(valor == null ? '' : valor).trim();
  var m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(s);
  if (m) return m[3] + '-' + _pad2(Number(m[2])) + '-' + _pad2(Number(m[1]));
  if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s;
  return s;
}

function montarLinhas(valores, display, cab, fuso, formatar) {
  var norm = cab.nomes.map(_norm);
  var colData = norm.indexOf('DATA');
  var colEquipe = norm.indexOf('EQUIPE');
  var colNota = norm.indexOf('NOTA');
  var linhas = [];
  var vazias = 0;
  for (var i = cab.linhaIndice + 1; i < display.length; i++) {
    var linhaDisp = display[i];
    var vazia = linhaDisp.every(function (c) { return String(c == null ? '' : c).trim() === ''; });
    if (vazia) { vazias++; continue; }
    var colunas = {};
    for (var j = 0; j < cab.nomes.length; j++) {
      colunas[cab.nomes[j]] = String(linhaDisp[j] == null ? '' : linhaDisp[j]).trim();
    }
    linhas.push({
      linha: i + 1,
      data: dataIso(valores[i][colData], fuso, formatar),
      equipe: String(linhaDisp[colEquipe] == null ? '' : linhaDisp[colEquipe]).trim(),
      nota: String(linhaDisp[colNota] == null ? '' : linhaDisp[colNota]).trim(),
      colunas: colunas
    });
  }
  return { linhas: linhas, vazias: vazias };
}

function lotes(linhas, tamanho) {
  tamanho = tamanho || 500;
  var out = [];
  for (var i = 0; i < linhas.length; i += tamanho) out.push(linhas.slice(i, i + tamanho));
  return out;
}

// Número da linha da planilha ou null quando o erro é geral (sem linha, ou linha 0).
function _linhaDoErro(e) {
  var n = e == null ? null : e.linha;
  if (n === null || n === undefined || n === '') return null;
  n = Number(n);
  return isFinite(n) && n > 0 ? n : null;
}

// Texto estável dos erros: 'codigo|linha' ordenados por código e linha, juntos por ';'.
// Erro geral (sem linha) sai como 'codigo|' e vem antes dos de linha do mesmo código.
function assinaturaErros(erros) {
  return (erros || []).slice().sort(function (a, b) {
    var ca = String(a.codigo), cb = String(b.codigo);
    if (ca < cb) return -1;
    if (ca > cb) return 1;
    var la = _linhaDoErro(a), lb = _linhaDoErro(b);
    return (la === null ? 0 : la) - (lb === null ? 0 : lb);
  }).map(function (e) {
    var l = _linhaDoErro(e);
    return e.codigo + '|' + (l === null ? '' : l);
  }).join(';');
}

// Decide se manda e-mail (D24). Avisos nunca disparam.
function deveEnviarEmail(resultado, assinaturaAnterior) {
  resultado = resultado || {};
  var anterior = assinaturaAnterior || '';
  if (resultado.falhaEnvio ||
      ['erro', 'incompleta', 'remocao_bloqueada'].indexOf(resultado.status) >= 0 ||
      ['CABECALHO_DIFERENTE', 'EM_ANDAMENTO'].indexOf(resultado.codigo) >= 0) {
    return { enviar: true, assinatura: anterior };
  }
  if (resultado.status === 'ok_com_erros') {
    var ass = assinaturaErros(resultado.erros_lista);
    // O concluir devolve só os 50 primeiros erros em erros_lista; 'erros' é o total. Lista cortada
    // (total maior que a lista) → o total entra na assinatura, para um erro novo além dos 50 gerar e-mail.
    // Lista completa: assinatura igual à de antes (sem o total).
    var total = Number(resultado.erros);
    var tamanho = (resultado.erros_lista || []).length;
    if (resultado.erros != null && isFinite(total) && total > tamanho) ass += ';#total=' + total;
    return { enviar: ass !== anterior, assinatura: ass };
  }
  return { enviar: false, assinatura: '' };
}

function textoEmail(resultado, urlPainel) {
  resultado = resultado || {};
  var lista = resultado.erros_lista || [];
  var assunto;
  if (resultado.status === 'ok_com_erros') {
    var n = resultado.erros != null ? resultado.erros : lista.length;
    assunto = 'Programação: sincronização com ' + n + ' erro(s)';
  } else {
    assunto = 'Programação: sincronização falhou (' + (resultado.codigo || resultado.status || 'FALHA_ENVIO') + ')';
  }
  var linhas = [];
  if (resultado.mensagem) linhas.push(resultado.mensagem);
  var quarentena = Number(resultado.quarentena);
  if (isFinite(quarentena) && quarentena > 0) {
    linhas.push('Quarentena: ' + quarentena + ' linha(s) desta sincronização (aba trocada?) ficam em quarentena: ' +
      'marcadas como removidas e fora do painel até a aba certa voltar (só saem numa sincronização que não seja ' +
      'bloqueada). As linhas antigas seguem ativas; corrija a aba.');
  }
  lista.slice(0, 20).forEach(function (e) {
    var l = _linhaDoErro(e);
    linhas.push((l === null ? 'Geral' : 'Linha ' + l) + ' — ' + e.codigo + ' — ' + e.mensagem);
  });
  if (lista.length > 20) linhas.push('... e mais ' + (lista.length - 20) + ' erro(s) no painel.');
  if (urlPainel) linhas.push('Painel: ' + urlPainel);
  return { assunto: assunto, corpo: linhas.join('\n') };
}
