'use strict';
// POST /api/programacao (Vercel): recebe a sincronizacao do Apps Script e repassa
// ao banco (funcoes prog_sinc_*) com a chave secreta. Contrato: PRD > Sincronizacao da programacao.
// Nunca registra nem devolve segredo, chave, corpo ou headers do Supabase.
const crypto = require('crypto');

const ACOES = ['iniciar', 'lote', 'concluir'];
const MAX_LINHAS = 500;
const STATUS_POR_CODIGO = {
  CABECALHO_DIFERENTE: 422,
  EM_ANDAMENTO: 409,
  SINCRONIZACAO_INVALIDA: 400,
};

function responder(res, status, corpo) {
  res.status(status).json(corpo);
}

function segredoConfere(req) {
  const esperado = process.env.SINCRONIZACAO_SEGREDO;
  if (!esperado) return false;
  const h = (req.headers && (req.headers.authorization || req.headers.Authorization)) || '';
  if (typeof h !== 'string' || !h.startsWith('Bearer ')) return false;
  const recebido = Buffer.from(h.slice(7));
  const alvo = Buffer.from(esperado);
  if (recebido.length !== alvo.length) return false;
  return crypto.timingSafeEqual(recebido, alvo);
}

function lerCorpo(req) {
  const b = req.body;
  if (b && typeof b === 'object' && !Buffer.isBuffer(b)) return b;
  if (typeof b === 'string' || Buffer.isBuffer(b)) {
    try {
      const o = JSON.parse(b.toString());
      return o && typeof o === 'object' && !Array.isArray(o) ? o : null;
    } catch (e) {
      return null;
    }
  }
  return null;
}

module.exports = async function (req, res) {
  if (req.method !== 'POST') {
    res.setHeader('Allow', 'POST');
    return responder(res, 405, { ok: false, codigo: 'METODO_INVALIDO' });
  }
  if (!segredoConfere(req)) {
    return responder(res, 401, { ok: false, codigo: 'NAO_AUTORIZADO' });
  }

  const corpo = lerCorpo(req);
  if (!corpo) return responder(res, 400, { ok: false, codigo: 'JSON_INVALIDO' });
  const { acao, ...p } = corpo;
  if (!ACOES.includes(acao)) return responder(res, 400, { ok: false, codigo: 'ACAO_INVALIDA' });
  if (acao === 'lote') {
    if (!Array.isArray(p.linhas)) return responder(res, 400, { ok: false, codigo: 'LINHAS_INVALIDAS' });
    if (p.linhas.length > MAX_LINHAS) return responder(res, 413, { ok: false, codigo: 'LOTE_GRANDE' });
  }

  const url = process.env.SUPABASE_URL;
  const chave = process.env.SUPABASE_CHAVE_SECRETA;
  if (!url || !chave) return responder(res, 500, { ok: false, codigo: 'CONFIGURACAO' });

  const cabecalhos = { apikey: chave, 'Content-Type': 'application/json' };
  if (chave.startsWith('eyJ')) cabecalhos.Authorization = `Bearer ${chave}`;

  let resp;
  try {
    resp = await fetch(`${url.replace(/\/+$/, '')}/rest/v1/rpc/prog_sinc_${acao}`, {
      method: 'POST',
      headers: cabecalhos,
      body: JSON.stringify({ p }),
    });
  } catch (e) {
    console.error('programacao: falha de rede', e && e.name);
    return responder(res, 502, { ok: false, codigo: 'FALHA_BANCO', mensagem: 'Falha ao gravar no banco' });
  }

  let dados = null;
  try {
    dados = await resp.json();
  } catch (e) {
    dados = null;
  }

  if (!resp.ok || !dados || typeof dados !== 'object') {
    const codigoPg = dados && typeof dados.code === 'string' ? dados.code : undefined;
    console.error('programacao: erro do banco', 'status', resp.status, 'code', codigoPg);
    return responder(res, 502, { ok: false, codigo: 'FALHA_BANCO', mensagem: 'Falha ao gravar no banco' });
  }

  if (dados.ok === false) {
    return responder(res, STATUS_POR_CODIGO[dados.codigo] || 400, dados);
  }
  if (dados.ok !== true) {
    // Contrato do PRD: toda resposta das funcoes prog_sinc_* traz ok true|false.
    console.error('programacao: resposta do banco sem ok', 'status', resp.status);
    return responder(res, 502, { ok: false, codigo: 'FALHA_BANCO', mensagem: 'Falha ao gravar no banco' });
  }
  return responder(res, 200, dados);
};
