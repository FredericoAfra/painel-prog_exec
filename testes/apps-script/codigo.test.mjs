import { test } from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
// CODIGO_GS permite rodar a suíte contra uma cópia mutada (prova de que os testes pegam a regressão).
const CODIGO_GS = process.env.CODIGO_GS || path.join(RAIZ, 'apps-script', 'Codigo.gs');
const SEGREDO = 'segredo-super-secreto-123';
const CAB = ['DATA', 'SEMANA', 'NOTA', 'STATUS', 'POSTE', 'INTERVENÇAO', 'PEP', 'DESCRIÇÃO ', 'LOCALIDADE ', 'EQUIPE', 'CLIENTES ATENDIDOS', 'OBSERVAÇÃO'];

function linhaPlan(dia, nota, equipe) {
  return [`${dia}/12/2026`, '50', nota, 'LIBERADA', '', '', '', 'desc', 'loc', equipe, '', ''];
}

// Monta o ambiente falso. respostas: função (corpo) => {codigo, corpo} | Error (lança).
// Se r.codigo for um Error, getResponseCode() lança (resposta corrompida).
// leitura: 'ok' | 'abrirLanca' | 'abaInexistente' | 'valoresLanca' | 'displayLanca'.
// valores: o que getValues() devolve (padrão: o próprio display). mailLanca: MailApp.sendEmail lança.
// abas: nomes das abas, na ordem de getSheets() (padrão: só PROG_OBRA_EXPS; com 'abaInexistente', duas outras).
// getSheetByName procura pelo nome exato; 'procuradas' e 'lidas' registram os nomes pedidos e os lidos.
function ambiente({ props = {}, display, valores, respostas, lockOk = true, leitura = 'ok', mailLanca = false, codigoArq = CODIGO_GS, abas }) {
  const proibido = (nome) => () => { throw new Error('ESCRITA PROIBIDA: ' + nome); };
  const chamadas = [];
  const emails = [];
  const logs = [];
  const lock = { liberado: 0 };
  const propriedades = { PLANILHA_ID: 'ID-FALSO', URL_API: 'https://api.exemplo/api/programacao', SEGREDO, EMAIL_AVISO: 'resp@exemplo', ...props };
  for (const k of Object.keys(propriedades)) if (propriedades[k] === undefined) delete propriedades[k];
  // As exceções falsas carregam o ID e o segredo, como uma mensagem real do Google poderia carregar o ID.
  const erroGoogle = (o) => new Error(`${o}: ${propriedades.PLANILHA_ID} ${SEGREDO} ${propriedades.URL_API}`);
  const intervalo = {
    getValues: () => { if (leitura === 'valoresLanca') throw erroGoogle('getValues'); return valores || display; },
    getDisplayValues: () => { if (leitura === 'displayLanca') throw erroGoogle('getDisplayValues'); return display; },
    setValue: proibido('setValue'), setValues: proibido('setValues'), clear: proibido('clear')
  };
  const procuradas = [];
  const lidas = [];
  const nomesAbas = abas || (leitura === 'abaInexistente' ? ['Resumo', 'Planilha1'] : ['PROG_OBRA_EXPS']);
  const objAbas = nomesAbas.map((nome) => ({
    getName: () => nome,
    getDataRange: () => { lidas.push(nome); return intervalo; },
    appendRow: proibido('appendRow'), deleteRow: proibido('deleteRow'), clear: proibido('clear')
  }));
  const planilha = {
    getSheets: () => objAbas.slice(),
    getSheetByName: (n) => { procuradas.push(n); return objAbas.find((a) => a.getName() === n) || null; },
    getSpreadsheetTimeZone: () => 'America/Belem',
    insertSheet: proibido('insertSheet')
  };
  const gatilhos = [];
  const estado = { mailLanca };
  const ctx = {
    console,
    SpreadsheetApp: {
      openById: () => { if (leitura === 'abrirLanca') throw erroGoogle('openById'); return planilha; }
    },
    UrlFetchApp: {
      fetch: (url, opts) => {
        const corpo = JSON.parse(opts.payload);
        chamadas.push({ url, opts, corpo });
        const r = respostas(corpo, chamadas.length);
        if (r instanceof Error) throw r;
        return { getResponseCode: () => { if (r.codigo instanceof Error) throw r.codigo; return r.codigo; }, getContentText: () => (typeof r.corpo === 'string' ? r.corpo : JSON.stringify(r.corpo)) };
      }
    },
    MailApp: { sendEmail: (...a) => { if (estado.mailLanca) throw erroGoogle('sendEmail'); emails.push(a); } },
    PropertiesService: {
      getScriptProperties: () => ({
        getProperty: (k) => (k in propriedades ? propriedades[k] : null),
        setProperty: (k, v) => { propriedades[k] = v; }
      })
    },
    LockService: { getScriptLock: () => ({ tryLock: () => lockOk, releaseLock: () => { lock.liberado++; } }) },
    ScriptApp: {
      getProjectTriggers: () => gatilhos.slice(),
      deleteTrigger: (g) => gatilhos.splice(gatilhos.indexOf(g), 1),
      newTrigger: (fn) => {
        const t = { fn, tipo: [] };
        const b = {
          timeBased: () => { t.tipo.push('timeBased'); return b; },
          everyHours: (n) => { t.tipo.push('everyHours' + n); return b; },
          create: () => { t.getHandlerFunction = () => fn; gatilhos.push(t); return t; }
        };
        return b;
      }
    },
    Utilities: { formatDate: (d, tz, f) => `fmt(${f},${tz})` },
    Logger: { log: (m) => logs.push(String(m)) }
  };
  vm.createContext(ctx);
  for (const arq of [path.join(RAIZ, 'apps-script', 'Logica.gs'), codigoArq]) {
    vm.runInContext(fs.readFileSync(arq, 'utf8'), ctx, { filename: arq });
  }
  return { ctx, chamadas, emails, logs, propriedades, gatilhos, lock, estado, procuradas, lidas };
}

const okPadrao = (c) => {
  if (c.acao === 'iniciar') return { codigo: 200, corpo: { ok: true, id: 77 } };
  if (c.acao === 'lote') return { codigo: 200, corpo: { ok: true, recebidas: c.linhas.length, gravadas: c.linhas.length, erros: 0, avisos: 0 } };
  return { codigo: 200, corpo: { ok: true, status: 'ok', inseridas: 3, atualizadas: 0, restauradas: 0, removidas: 0, erros: 0, avisos: 0, erros_lista: [] } };
};

const DISPLAY3 = [['Programação', '', ''], CAB, linhaPlan('10', '1001', 'PA-A'), linhaPlan('10', '1002', 'PA-B'), linhaPlan('11', '1003', 'PA-A')];

test('cabeçalho na linha 2 e 3 linhas: iniciar, lote, concluir com Authorization', () => {
  const a = ambiente({ display: DISPLAY3, respostas: okPadrao });
  a.ctx.sincronizar();
  assert.deepEqual(a.chamadas.map((c) => c.corpo.acao), ['iniciar', 'lote', 'concluir']);
  for (const c of a.chamadas) {
    assert.equal(c.opts.headers.Authorization, 'Bearer ' + SEGREDO);
    assert.equal(c.opts.muteHttpExceptions, true);
    assert.equal(c.opts.contentType, 'application/json');
  }
  const ini = a.chamadas[0].corpo;
  assert.equal(ini.origem, 'apps-script');
  assert.equal(ini.total_linhas, 3);
  assert.equal(ini.cabecalho.length, 12);
  assert.equal(ini.cabecalho[7], 'DESCRIÇÃO');
  const lote = a.chamadas[1].corpo;
  assert.equal(lote.id, 77);
  assert.equal(lote.linhas.length, 3);
  assert.equal(lote.linhas[0].linha, 3);
  assert.equal(lote.linhas[0].nota, '1001');
  assert.equal(a.chamadas[2].corpo.id, 77);
  assert.equal(a.emails.length, 0);
});

test('422 no iniciar: 1 e-mail e nenhum lote', () => {
  const a = ambiente({
    display: DISPLAY3,
    respostas: () => ({ codigo: 422, corpo: { ok: false, codigo: 'CABECALHO_DIFERENTE', mensagem: 'x' } })
  });
  a.ctx.sincronizar();
  assert.equal(a.chamadas.length, 1);
  assert.equal(a.emails.length, 1);
  assert.equal(a.emails[0][0], 'resp@exemplo');
  assert.match(a.emails[0][1], /CABECALHO_DIFERENTE/);
});

test('sem cabeçalho: iniciar com cabecalho [] e e-mail', () => {
  const a = ambiente({
    display: [['x', 'y'], ['1', '2']],
    respostas: () => ({ codigo: 422, corpo: { ok: false, codigo: 'CABECALHO_DIFERENTE' } })
  });
  a.ctx.sincronizar();
  assert.equal(a.chamadas.length, 1);
  assert.deepEqual(Array.from(a.chamadas[0].corpo.cabecalho), []);
  assert.equal(a.emails.length, 1);
});

for (const [http, codigo] of [[401, 'NAO_AUTORIZADO'], [400, 'JSON_INVALIDO'], [409, 'EM_ANDAMENTO'], [502, 'FALHA_BANCO'], [500, 'CONFIGURACAO']]) {
  test(`HTTP ${http} (${codigo}) vira falha e dispara e-mail`, () => {
    const a = ambiente({ display: DISPLAY3, respostas: () => ({ codigo: http, corpo: { ok: false, codigo } }) });
    a.ctx.sincronizar();
    assert.equal(a.emails.length, 1);
    assert.equal(a.chamadas.length, 1);
  });
}

test('falha no lote (401) também e-mail, sem concluir', () => {
  const a = ambiente({
    display: DISPLAY3,
    respostas: (c) => (c.acao === 'iniciar' ? okPadrao(c) : { codigo: 401, corpo: { ok: false, codigo: 'NAO_AUTORIZADO' } })
  });
  a.ctx.sincronizar();
  assert.deepEqual(a.chamadas.map((c) => c.corpo.acao), ['iniciar', 'lote']);
  assert.equal(a.emails.length, 1);
});

test('exceção de rede vira FALHA_ENVIO e e-mail', () => {
  const a = ambiente({ display: DISPLAY3, respostas: () => new Error('timeout') });
  a.ctx.sincronizar();
  assert.equal(a.emails.length, 1);
  assert.match(a.emails[0][1], /FALHA_ENVIO/);
});

test('ok_com_erros repetido com os mesmos erros: só 1 e-mail', () => {
  const erros = [{ codigo: 'EQUIPE_DESCONHECIDA', linha: 4, mensagem: 'm' }];
  const resp = (c) => (c.acao === 'concluir'
    ? { codigo: 200, corpo: { ok: true, status: 'ok_com_erros', erros: 1, avisos: 0, erros_lista: erros } }
    : okPadrao(c));
  const a = ambiente({ display: DISPLAY3, respostas: resp });
  a.ctx.sincronizar();
  a.ctx.sincronizar();
  assert.equal(a.emails.length, 1);
  assert.equal(a.propriedades.ULTIMA_ASSINATURA_EMAIL, 'EQUIPE_DESCONHECIDA|4');
});

test('sincronização limpa depois de erros zera a assinatura', () => {
  const erros = [{ codigo: 'DATA_INVALIDA', linha: 3, mensagem: 'm' }];
  let modo = 'erro';
  const resp = (c) => (c.acao === 'concluir' && modo === 'erro'
    ? { codigo: 200, corpo: { ok: true, status: 'ok_com_erros', erros: 1, avisos: 0, erros_lista: erros } }
    : okPadrao(c));
  const a = ambiente({ display: DISPLAY3, respostas: resp });
  a.ctx.sincronizar();
  modo = 'ok';
  a.ctx.sincronizar();
  assert.equal(a.propriedades.ULTIMA_ASSINATURA_EMAIL, '');
  modo = 'erro';
  a.ctx.sincronizar();
  assert.equal(a.emails.length, 2);
});

// Nenhum valor de propriedade em texto de e-mail (assunto e corpo), log ou mensagem. Exceção: o NOME da aba,
// que a FALHA_LEITURA de aba ausente cita de propósito (decisão do responsável, 14/12/2026).
function semValores(a, ...textos) {
  const tudo = [...a.logs, ...a.emails.map((e) => e[1] + '\n' + e[2]), ...textos].join('\n');
  for (const v of [SEGREDO, 'ID-FALSO', 'https://api.exemplo', 'resp@exemplo']) {
    assert.ok(!tudo.includes(v), 'vazou: ' + v);
  }
}

test('propriedade faltando com EMAIL_AVISO: e-mail e erro com o nome, sem valores', () => {
  const a = ambiente({ props: { URL_API: undefined }, display: DISPLAY3, respostas: okPadrao });
  let msg = '';
  assert.throws(() => a.ctx.sincronizar(), (e) => {
    msg = e.message;
    assert.match(e.message, /URL_API/);
    return true;
  });
  assert.equal(a.chamadas.length, 0);
  assert.equal(a.emails.length, 1);
  assert.equal(a.emails[0][0], 'resp@exemplo');
  assert.match(a.emails[0][1], /PROPRIEDADE_AUSENTE/);
  assert.match(a.emails[0][2], /URL_API/);
  assert.equal(a.lock.liberado, 1);
  semValores(a, msg);
});

test('EMAIL_AVISO faltando: só erro claro com o nome, sem e-mail', () => {
  const a = ambiente({ props: { EMAIL_AVISO: undefined, SEGREDO: '  ' }, display: DISPLAY3, respostas: okPadrao });
  assert.throws(() => a.ctx.sincronizar(), (e) => {
    assert.match(e.message, /SEGREDO/);
    assert.match(e.message, /EMAIL_AVISO/);
    semValores(a, e.message);
    return true;
  });
  assert.equal(a.emails.length, 0);
  assert.equal(a.chamadas.length, 0);
  assert.equal(a.lock.liberado, 1);
});

// Erros ao LER a planilha: viram FALHA_LEITURA com e-mail, sem lançar e sem vazar valores (D24).
const CASOS_LEITURA = [
  ['abrirLanca', /abrir a planilha.*PLANILHA_ID/],
  ['abaInexistente', /Aba "PROG_OBRA_EXPS" não encontrada na planilha\. Abas existentes: "Resumo", "Planilha1"\..*propriedade ABA/],
  ['valoresLanca', /ler os dados/],
  ['displayLanca', /ler os dados/]
];
for (const [leitura, msgEsperada] of CASOS_LEITURA) {
  test(`erro de leitura (${leitura}): FALHA_LEITURA, e-mail, nenhuma chamada à API, lock liberado`, () => {
    const a = ambiente({ display: DISPLAY3, respostas: okPadrao, leitura });
    const r = a.ctx.sincronizar();
    assert.equal(r.falhaEnvio, true);
    assert.equal(r.codigo, 'FALHA_LEITURA');
    assert.match(r.mensagem, msgEsperada);
    assert.equal(a.chamadas.length, 0);
    assert.equal(a.emails.length, 1);
    assert.equal(a.emails[0][0], 'resp@exemplo');
    assert.match(a.emails[0][1], /FALHA_LEITURA/);
    assert.match(a.emails[0][2], msgEsperada);
    assert.ok(a.logs.includes('Falha: FALHA_LEITURA'));
    assert.equal(a.lock.liberado, 1);
    semValores(a, r.mensagem);
  });
}

// Aba obrigatória pelo nome (decisão do responsável, 14/12/2026): padrão PROG_OBRA_EXPS, sobrescrito pela
// propriedade ABA; nunca a primeira aba; ausente → FALHA_LEITURA com e-mail e nada enviado ao banco.
test('aba existente: sem a propriedade ABA lê PROG_OBRA_EXPS pelo nome, mesmo não sendo a primeira', () => {
  const a = ambiente({ display: DISPLAY3, respostas: okPadrao, abas: ['Resumo', 'PROG_OBRA_EXPS', 'Outra'] });
  const r = a.ctx.sincronizar();
  assert.equal(r.status, 'ok');
  assert.deepEqual(a.procuradas, ['PROG_OBRA_EXPS']);
  assert.deepEqual(a.lidas, ['PROG_OBRA_EXPS']);
  assert.deepEqual(a.chamadas.map((c) => c.corpo.acao), ['iniciar', 'lote', 'concluir']);
  assert.equal(a.emails.length, 0);
  assert.equal(a.ctx.ABA_PADRAO, 'PROG_OBRA_EXPS');
});

test('aba ausente: FALHA_LEITURA citando a aba procurada e as existentes, e-mail e nada enviado ao banco', () => {
  const a = ambiente({ display: DISPLAY3, respostas: okPadrao, abas: ['Resumo', 'PROG_2025'] });
  const r = a.ctx.sincronizar();
  assert.equal(r.falhaEnvio, true);
  assert.equal(r.codigo, 'FALHA_LEITURA');
  assert.match(r.mensagem, /Aba "PROG_OBRA_EXPS" não encontrada na planilha\. Abas existentes: "Resumo", "PROG_2025"\./);
  assert.equal(a.chamadas.length, 0);
  assert.deepEqual(a.lidas, []);
  assert.equal(a.emails.length, 1);
  assert.match(a.emails[0][1], /FALHA_LEITURA/);
  assert.equal(a.emails[0][2], r.mensagem);
  assert.ok(a.logs.includes('Falha: FALHA_LEITURA'));
  assert.equal(a.lock.liberado, 1);
  semValores(a, r.mensagem);
});

test('propriedade ABA diferente: lê a aba indicada; se ela não existe, falha sem cair no padrão nem na primeira', () => {
  const a = ambiente({ props: { ABA: ' PROG_2027 ' }, display: DISPLAY3, respostas: okPadrao, abas: ['PROG_OBRA_EXPS', 'PROG_2027'] });
  assert.equal(a.ctx.sincronizar().status, 'ok');
  assert.deepEqual(a.procuradas, ['PROG_2027']);
  assert.deepEqual(a.lidas, ['PROG_2027']);

  const b = ambiente({ props: { ABA: 'PROG_2028' }, display: DISPLAY3, respostas: okPadrao, abas: ['PROG_OBRA_EXPS', 'PROG_2027'] });
  const r = b.ctx.sincronizar();
  assert.equal(r.codigo, 'FALHA_LEITURA');
  assert.match(r.mensagem, /Aba "PROG_2028" não encontrada.*"PROG_OBRA_EXPS", "PROG_2027"/);
  assert.deepEqual(b.lidas, []);
  assert.equal(b.chamadas.length, 0);
  assert.equal(b.emails.length, 1);
});

test('nunca usa a primeira aba: o código não indexa getSheets() e a primeira aba nunca é lida', () => {
  const src = fs.readFileSync(CODIGO_GS, 'utf8');
  assert.doesNotMatch(src, /getSheets\(\)\s*\[|getActiveSheet/);
  // A primeira aba tem dados válidos, mas só a aba pelo nome é lida.
  const a = ambiente({ display: DISPLAY3, respostas: okPadrao, abas: ['Planilha1', 'PROG_OBRA_EXPS'] });
  a.ctx.sincronizar();
  assert.deepEqual(a.lidas, ['PROG_OBRA_EXPS']);
  // Só a primeira aba existe (com dados): falha, sem ler nem enviar.
  const b = ambiente({ display: DISPLAY3, respostas: okPadrao, abas: ['Planilha1'] });
  assert.equal(b.ctx.sincronizar().codigo, 'FALHA_LEITURA');
  assert.deepEqual(b.lidas, []);
  assert.equal(b.chamadas.length, 0);
});

test('concluir remocao_bloqueada com quarentena: e-mail mostra a quarentena e o log a conta', () => {
  const a = ambiente({ display: DISPLAY3, respostas: (c) => (c.acao === 'concluir'
    ? { codigo: 200, corpo: { ok: true, status: 'remocao_bloqueada', inseridas: 900, atualizadas: 0, restauradas: 0, removidas: 0, quarentena: 900, erros: 1, avisos: 0, erros_lista: [{ codigo: 'REMOCAO_EM_MASSA', linha: null, mensagem: 'marcaria 100 de 100' }] } }
    : okPadrao(c)) });
  a.ctx.sincronizar();
  assert.equal(a.emails.length, 1);
  assert.match(a.emails[0][1], /remocao_bloqueada/);
  assert.match(a.emails[0][2], /Quarentena: 900 linha\(s\)/);
  assert.ok(a.logs.some((l) => / quarentena=900$/.test(l)), a.logs.join('\n'));
});

// Falhas (inclusive de leitura) repetem o e-mail a cada rodada enquanto durarem (PRD F2: e-mail
// "quando a sincronização falha"; o dedupe por assinatura vale só para o conjunto de erros das linhas).
// A assinatura dos erros de linha fica preservada, para não reenviar o mesmo conjunto depois.
test('mesmo erro de leitura em duas execuções: 2 e-mails e assinatura preservada', () => {
  const a = ambiente({ props: { ULTIMA_ASSINATURA_EMAIL: 'EQUIPE_DESCONHECIDA|4' }, display: DISPLAY3, respostas: okPadrao, leitura: 'abrirLanca' });
  a.ctx.sincronizar();
  a.ctx.sincronizar();
  assert.equal(a.emails.length, 2);
  assert.equal(a.propriedades.ULTIMA_ASSINATURA_EMAIL, 'EQUIPE_DESCONHECIDA|4');
  assert.equal(a.lock.liberado, 2);
});

for (const [nome, corpo] of [['sem id', { ok: true }], ['id vazio', { ok: true, id: '' }], ['id nulo', { ok: true, id: null }], ['sem ok', { id: 5 }]]) {
  test(`iniciar 2xx ${nome}: falha com e-mail e nenhum lote`, () => {
    const a = ambiente({ display: DISPLAY3, respostas: (c) => (c.acao === 'iniciar' ? { codigo: 200, corpo } : okPadrao(c)) });
    const r = a.ctx.sincronizar();
    assert.equal(r.falhaEnvio, true);
    assert.equal(r.codigo, 'FALHA_ENVIO');
    assert.deepEqual(a.chamadas.map((c) => c.corpo.acao), ['iniciar']);
    assert.equal(a.emails.length, 1);
  });
}

test('concluir 2xx sem status reconhecido: falha com e-mail', () => {
  const a = ambiente({ display: DISPLAY3, respostas: (c) => (c.acao === 'concluir' ? { codigo: 200, corpo: { ok: true, erros: 0, avisos: 0 } } : okPadrao(c)) });
  const r = a.ctx.sincronizar();
  assert.equal(r.codigo, 'FALHA_ENVIO');
  assert.equal(a.emails.length, 1);
});

for (const status of ['erro', 'incompleta', 'remocao_bloqueada']) {
  test(`concluir com status ${status} (contrato do PRD): e-mail`, () => {
    const a = ambiente({ display: DISPLAY3, respostas: (c) => (c.acao === 'concluir'
      ? { codigo: 200, corpo: { ok: true, status, inseridas: 0, atualizadas: 0, restauradas: 0, removidas: 0, erros: 1, avisos: 0, erros_lista: [{ codigo: 'SINCRONIZACAO_INCOMPLETA', linha: 0, mensagem: 'm' }] } }
      : okPadrao(c)) });
    const r = a.ctx.sincronizar();
    assert.equal(r.status, status);
    assert.equal(a.emails.length, 1);
    assert.match(a.emails[0][2], /SINCRONIZACAO_INCOMPLETA/);
  });
}

// Prova por mutação: sem o try/catch da leitura, o erro cai no catch geral e perde o código
// FALHA_LEITURA e a mensagem que diz o que conferir (os testes acima detectam a remoção).
test('mutação: removendo o try/catch da leitura, os erros de leitura perdem FALHA_LEITURA', () => {
  const src = fs.readFileSync(CODIGO_GS, 'utf8');
  const mutado = src.replace(/(function _lerPlanilha\(cfg\) \{(?:(?!\nfunction )[\s\S])*?\} catch \(e\) \{)/, '$1\n    throw e;');
  assert.notEqual(mutado, src, 'a mutação não encontrou o try/catch de _lerPlanilha');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'codigo-gs-mut-'));
  const arq = path.join(dir, 'Codigo.gs');
  fs.writeFileSync(arq, mutado);
  try {
    for (const leitura of ['abrirLanca', 'valoresLanca', 'displayLanca']) {
      const a = ambiente({ display: DISPLAY3, respostas: okPadrao, leitura, codigoArq: arq });
      const r = a.ctx.sincronizar();
      assert.notEqual(r.codigo, 'FALHA_LEITURA');
      assert.equal(r.codigo, 'FALHA_ENVIO');
    }
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

// Exceção INESPERADA em qualquer ponto depois da leitura (montagem, chamadas, resposta corrompida):
// vira FALHA_ENVIO com mensagem fixa e e-mail, sem lançar (senão o gatilho falha em silêncio, D24).
const LINHA_CAB = ['Programação', '', ''];
const erroResposta = () => new Error('getResponseCode: ID-FALSO ' + SEGREDO);
const CASOS_INESPERADOS = [
  ['linha nula antes do cabeçalho', { display: [null, CAB, linhaPlan('10', '1001', 'PA-A')], respostas: okPadrao }, [], 'montagem'],
  ['linha nula depois do cabeçalho', { display: [LINHA_CAB, CAB, linhaPlan('10', '1001', 'PA-A'), null], respostas: okPadrao }, [], 'montagem'],
  ['valores com menos linhas que display', { display: DISPLAY3, valores: DISPLAY3.slice(0, 3), respostas: okPadrao }, [], 'montagem'],
  ['getResponseCode lança no iniciar', { display: DISPLAY3, respostas: () => ({ codigo: erroResposta() }) }, ['iniciar'], 'iniciar'],
  ['getResponseCode lança no lote', { display: DISPLAY3, respostas: (c) => (c.acao === 'lote' ? { codigo: erroResposta() } : okPadrao(c)) }, ['iniciar', 'lote'], 'lote 1/1'],
  ['getResponseCode lança no concluir', { display: DISPLAY3, respostas: (c) => (c.acao === 'concluir' ? { codigo: erroResposta() } : okPadrao(c)) }, ['iniciar', 'lote', 'concluir'], 'concluir']
];
for (const [nome, opcoes, acoes, etapa] of CASOS_INESPERADOS) {
  test(`exceção inesperada (${nome}): FALHA_ENVIO, e-mail, mensagem fixa, lock liberado`, () => {
    const a = ambiente(opcoes);
    const r = a.ctx.sincronizar();
    assert.equal(r.falhaEnvio, true);
    assert.equal(r.codigo, 'FALHA_ENVIO');
    assert.equal(r.mensagem, a.ctx.MSG_ERRO_INESPERADO + ' Etapa: ' + etapa + '.');
    assert.deepEqual(a.chamadas.map((c) => c.corpo.acao), acoes);
    assert.equal(a.emails.length, 1);
    assert.match(a.emails[0][1], /FALHA_ENVIO/);
    assert.equal(a.emails[0][2], r.mensagem);
    assert.ok(!/Cannot|null|undefined|getResponseCode/.test(a.emails[0][2] + a.logs.join('\n')), 'texto da exceção vazou');
    assert.ok(a.logs.includes('Falha: FALHA_ENVIO'));
    assert.equal(a.lock.liberado, 1);
    semValores(a, r.mensagem);
  });
}

test('etapa do lote indica N/M com mais de um lote', () => {
  const muitas = [LINHA_CAB, CAB];
  for (let i = 0; i < 501; i++) muitas.push(linhaPlan('10', String(2000 + i), 'PA-A'));
  const a = ambiente({ display: muitas, respostas: (c, n) => (c.acao === 'lote' && n === 3 ? { codigo: erroResposta() } : okPadrao(c)) });
  const r = a.ctx.sincronizar();
  assert.match(r.mensagem, /Etapa: lote 2\/2\./);
  assert.equal(a.emails.length, 1);
});

// erros_lista corrompida no concluir: FALHA_ENVIO com e-mail, sem exceção e sem o conteúdo no log/e-mail.
const CORROMPIDO = 'CONTEUDO-CORROMPIDO ' + SEGREDO;
const LISTAS_RUINS = [['texto', CORROMPIDO], ['objeto', { x: CORROMPIDO }], ['[null]', [null]], ['[texto]', [CORROMPIDO]]];
for (const status of ['ok_com_erros', 'erro']) {
  for (const [nome, lista] of LISTAS_RUINS) {
    test(`concluir ${status} com erros_lista ${nome}: FALHA_ENVIO, 1 e-mail, nada corrompido vaza`, () => {
      const a = ambiente({ display: DISPLAY3, respostas: (c) => (c.acao === 'concluir'
        ? { codigo: 200, corpo: { ok: true, status, erros: CORROMPIDO, avisos: CORROMPIDO, erros_lista: lista } }
        : okPadrao(c)) });
      const r = a.ctx.sincronizar();
      assert.equal(r.falhaEnvio, true);
      assert.equal(r.codigo, 'FALHA_ENVIO');
      assert.equal(a.emails.length, 1);
      assert.match(a.emails[0][1], /FALHA_ENVIO/);
      const tudo = a.logs.join('\n') + a.emails.map((e) => e.join('\n')).join('\n') + r.mensagem;
      assert.ok(!tudo.includes('CONTEUDO-CORROMPIDO'), 'conteúdo corrompido vazou');
      semValores(a, r.mensagem);
      assert.equal(a.lock.liberado, 1);
    });
  }
  test(`concluir ${status} sem erros_lista: FALHA_ENVIO`, () => {
    const a = ambiente({ display: DISPLAY3, respostas: (c) => (c.acao === 'concluir' ? { codigo: 200, corpo: { ok: true, status, erros: 1, avisos: 0 } } : okPadrao(c)) });
    assert.equal(a.ctx.sincronizar().codigo, 'FALHA_ENVIO');
  });
}

test('log numérico: erros/avisos não numéricos viram NaN no log (ok com lista válida)', () => {
  const a = ambiente({ display: DISPLAY3, respostas: (c) => (c.acao === 'concluir'
    ? { codigo: 200, corpo: { ok: true, status: 'ok', erros: CORROMPIDO, avisos: CORROMPIDO, erros_lista: [] } } : okPadrao(c)) });
  a.ctx.sincronizar();
  assert.ok(!a.logs.join('\n').includes('CONTEUDO-CORROMPIDO'));
});

test('exceção inesperada repetida: 2 e-mails e assinatura dos erros de linha preservada', () => {
  const a = ambiente({ props: { ULTIMA_ASSINATURA_EMAIL: 'EQUIPE_DESCONHECIDA|4' }, display: [null, CAB], respostas: okPadrao });
  a.ctx.sincronizar();
  a.ctx.sincronizar();
  assert.equal(a.emails.length, 2);
  assert.equal(a.propriedades.ULTIMA_ASSINATURA_EMAIL, 'EQUIPE_DESCONHECIDA|4');
});

// MailApp falhando (cota, por exemplo): não lança, não troca a falha original, loga só códigos.
test('MailApp lança numa falha: resultado original preservado, sem exceção, log sem valores', () => {
  const a = ambiente({ display: DISPLAY3, respostas: () => ({ codigo: 422, corpo: { ok: false, codigo: 'CABECALHO_DIFERENTE' } }), mailLanca: true });
  const r = a.ctx.sincronizar();
  assert.equal(r.codigo, 'CABECALHO_DIFERENTE');
  assert.equal(a.emails.length, 0);
  assert.ok(a.logs.includes('Falha: CABECALHO_DIFERENTE'));
  assert.ok(a.logs.includes('Falha ao enviar o e-mail de aviso (CABECALHO_DIFERENTE).'));
  assert.ok(a.logs.includes('E-mail de aviso enviado: não'));
  assert.equal(a.lock.liberado, 1);
  semValores(a);
});

test('MailApp lança após exceção inesperada: continua FALHA_ENVIO, sem exceção', () => {
  const a = ambiente({ display: [null, CAB], respostas: okPadrao, mailLanca: true });
  const r = a.ctx.sincronizar();
  assert.equal(r.codigo, 'FALHA_ENVIO');
  assert.ok(a.logs.includes('Falha ao enviar o e-mail de aviso (FALHA_ENVIO).'));
  assert.equal(a.lock.liberado, 1);
  semValores(a);
});

test('MailApp lança em ok_com_erros: assinatura não gravada, o aviso sai na rodada seguinte', () => {
  const erros = [{ codigo: 'EQUIPE_DESCONHECIDA', linha: 4, mensagem: 'm' }];
  const resp = (c) => (c.acao === 'concluir'
    ? { codigo: 200, corpo: { ok: true, status: 'ok_com_erros', erros: 1, avisos: 0, erros_lista: erros } }
    : okPadrao(c));
  const a = ambiente({ display: DISPLAY3, respostas: resp, mailLanca: true });
  a.ctx.sincronizar();
  assert.equal(a.emails.length, 0);
  assert.ok(!a.propriedades.ULTIMA_ASSINATURA_EMAIL);
  assert.ok(a.logs.includes('Falha ao enviar o e-mail de aviso (ok_com_erros).'));
  a.estado.mailLanca = false;
  a.ctx.sincronizar();
  assert.equal(a.emails.length, 1);
  assert.equal(a.propriedades.ULTIMA_ASSINATURA_EMAIL, 'EQUIPE_DESCONHECIDA|4');
});

test('MailApp lança com propriedade faltando: o erro continua sendo o da propriedade', () => {
  const a = ambiente({ props: { URL_API: undefined }, display: DISPLAY3, respostas: okPadrao, mailLanca: true });
  assert.throws(() => a.ctx.sincronizar(), (e) => {
    assert.match(e.message, /URL_API/);
    semValores(a, e.message);
    return true;
  });
  assert.equal(a.lock.liberado, 1);
});

// Prova por mutação: sem o catch geral, as exceções inesperadas escapam sem e-mail;
// sem o catch do MailApp, a exceção do e-mail escapa e mascara a falha original.
function comMutacao(regex, nomeMutacao, fn) {
  const src = fs.readFileSync(CODIGO_GS, 'utf8');
  const mutado = src.replace(regex, '$1\n      throw e;');
  assert.notEqual(mutado, src, 'a mutação não encontrou ' + nomeMutacao);
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'codigo-gs-mut-'));
  const arq = path.join(dir, 'Codigo.gs');
  fs.writeFileSync(arq, mutado);
  try { fn(arq); } finally { fs.rmSync(dir, { recursive: true, force: true }); }
}

test('mutação: removendo o catch geral, as exceções inesperadas escapam sem e-mail', () => {
  comMutacao(/(resultado = _executar\(cfg\);\s*\} catch \(e\) \{)/, 'o catch geral de sincronizar', (arq) => {
    for (const [, opcoes] of CASOS_INESPERADOS) {
      const a = ambiente({ ...opcoes, codigoArq: arq });
      assert.throws(() => a.ctx.sincronizar());
      assert.equal(a.emails.length, 0);
      assert.equal(a.lock.liberado, 1);
    }
  });
});

test('mutação: removendo o catch do MailApp, a exceção do e-mail escapa', () => {
  comMutacao(/(_enviarEmail\(cfg, resultado\);\s*\} catch \(e\) \{)/, 'o catch do MailApp', (arq) => {
    const a = ambiente({ display: DISPLAY3, respostas: () => ({ codigo: 422, corpo: { ok: false, codigo: 'CABECALHO_DIFERENTE' } }), mailLanca: true, codigoArq: arq });
    assert.throws(() => a.ctx.sincronizar(), /sendEmail/);
  });
});

test('mutação: removendo a validação de erros_lista, os testes de lista corrompida falham', () => {
  const src = fs.readFileSync(CODIGO_GS, 'utf8');
  const mutado = src.replace(/if \(\(lista !== undefined[^\n]*\n/, 'if (false) {\n');
  assert.notEqual(mutado, src, 'a mutação não encontrou a validação');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'codigo-gs-mut-'));
  const arq = path.join(dir, 'Codigo.gs');
  fs.writeFileSync(arq, mutado);
  try {
    for (const [, lista] of LISTAS_RUINS) {
      const a = ambiente({ display: DISPLAY3, codigoArq: arq, respostas: (c) => (c.acao === 'concluir'
        ? { codigo: 200, corpo: { ok: true, status: 'ok_com_erros', erros: 1, avisos: 0, erros_lista: lista } } : okPadrao(c)) });
      let falhou = false;
      try { const r = a.ctx.sincronizar(); falhou = r.codigo === 'FALHA_ENVIO' && !/lista de erros/.test(r.mensagem) ? false : r.codigo === 'FALHA_ENVIO' && /lista de erros/.test(r.mensagem); } catch (e) { falhou = false; }
      assert.equal(falhou, false, 'sem a validação a falha de formato não deve ser detectada');
    }
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test('lock não obtido: sai sem fazer nada', () => {
  const a = ambiente({ display: DISPLAY3, respostas: okPadrao, lockOk: false });
  a.ctx.sincronizar();
  assert.equal(a.chamadas.length, 0);
});

test('o SEGREDO nunca aparece em Logger.log', () => {
  const ok = ambiente({ display: DISPLAY3, respostas: okPadrao });
  ok.ctx.sincronizar();
  const ruim = ambiente({ display: DISPLAY3, respostas: () => ({ codigo: 401, corpo: { ok: false, codigo: 'NAO_AUTORIZADO' } }) });
  ruim.ctx.sincronizar();
  const rede = ambiente({ display: DISPLAY3, respostas: () => new Error('x') });
  rede.ctx.sincronizar();
  const teste = ambiente({ display: DISPLAY3, respostas: () => ({ codigo: 422, corpo: { ok: false, codigo: 'CABECALHO_DIFERENTE' } }) });
  teste.ctx.testarAvisoErro();
  for (const a of [ok, ruim, rede, teste]) {
    assert.ok(a.logs.length > 0);
    assert.ok(!a.logs.join('\n').includes(SEGREDO));
    assert.ok(!a.emails.some((e) => e.join('\n').includes(SEGREDO)));
  }
});

test('testarAvisoErro: iniciar origem teste, cabecalho TESTE, envia e-mail', () => {
  const a = ambiente({ display: DISPLAY3, respostas: () => ({ codigo: 422, corpo: { ok: false, codigo: 'CABECALHO_DIFERENTE' } }) });
  a.ctx.testarAvisoErro();
  assert.equal(a.chamadas.length, 1);
  assert.equal(a.chamadas[0].corpo.origem, 'teste');
  assert.deepEqual(Array.from(a.chamadas[0].corpo.cabecalho), ['TESTE']);
  assert.equal(a.emails.length, 1);
});

test('instalarGatilho: apaga os antigos e cria um de 3 em 3 horas', () => {
  const a = ambiente({ display: DISPLAY3, respostas: okPadrao });
  a.ctx.instalarGatilho();
  a.ctx.instalarGatilho();
  assert.equal(a.gatilhos.length, 1);
  assert.deepEqual(a.gatilhos[0].tipo, ['timeBased', 'everyHours3']);
});

test('Codigo.gs não usa métodos de escrita da planilha', () => {
  const src = fs.readFileSync(path.join(RAIZ, 'apps-script', 'Codigo.gs'), 'utf8');
  assert.ok(!/\.(setValue|setValues|insertSheet|deleteRow|appendRow|clear)\(/.test(src));
});

test('appsscript.json: fuso e escopo de planilha somente leitura', () => {
  const m = JSON.parse(fs.readFileSync(path.join(RAIZ, 'apps-script', 'appsscript.json'), 'utf8'));
  assert.equal(m.timeZone, 'America/Belem');
  assert.ok(m.oauthScopes.includes('https://www.googleapis.com/auth/spreadsheets.readonly'));
  assert.ok(!m.oauthScopes.some((s) => /\/auth\/spreadsheets$|drive/.test(s)));
});
