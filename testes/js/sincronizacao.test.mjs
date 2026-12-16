import test from 'node:test';
import assert from 'node:assert/strict';
import { carregar } from './carregar.mjs';

function montar(meta) {
  const proto = { hidden: true };
  const ctx = carregar(['web/js/formato.js', 'web/js/secoes/sincronizacao.js']);
  ctx.document = { querySelector: () => proto };
  const el = { hidden: true, innerHTML: '', className: '' };
  ctx.PAINEL.secoes.sincronizacao.render(el, {}, { formato: ctx.PAINEL.formato, dados: { meta } });
  return { el, proto };
}
const base = { fonte: 'supabase', referencia: '2026-12-15T10:00:00-03:00', ultima_atualizacao: '2026-12-15T09:00:00-03:00' };
const ok = { status: 'ok', fim: base.ultima_atualizacao, erros: 0, avisos: 0, erros_lista: [], avisos_lista: [] };

test('sem meta.sincronizacao: oculta', () => {
  const { el } = montar({ ...base });
  assert.equal(el.hidden, true);
});
test('ok e em dia: oculta', () => {
  const { el } = montar({ ...base, sincronizacao: ok });
  assert.equal(el.hidden, true);
});
test('falha: mensagem ou status', () => {
  let { el } = montar({ ...base, sincronizacao: { ...ok, status: 'erro', mensagem: 'sem acesso' } });
  assert.equal(el.hidden, false);
  assert.match(el.innerHTML, /A sincronização de 15\/12\/2026 09:00 falhou: sem acesso\./);
  assert.match(el.innerHTML, /data-ref="sinc.status" data-valor="erro"/);
  for (const st of ['incompleta', 'remocao_bloqueada']) {
    ({ el } = montar({ ...base, sincronizacao: { ...ok, status: st } }));
    assert.match(el.innerHTML, new RegExp('falhou: ' + st + '\\.'));
  }
});
test('ok_com_erros: contagem, aviso e tabela de erros', () => {
  const s = { ...ok, status: 'ok_com_erros', erros: 2, avisos: 1,
    erros_lista: [{ linha: 14, codigo: 'DATA_INVALIDA', mensagem: 'x<y' }, { linha: 20, codigo: 'NOTA_INVALIDA', mensagem: 'b' }],
    avisos_lista: [{ linha: 40, codigo: 'LINHA_DUPLICADA', mensagem: 'c' }] };
  const { el } = montar({ ...base, sincronizacao: s });
  assert.match(el.innerHTML, /registrou 2 erros e 1 aviso</);
  assert.match(el.innerHTML, /<summary>Ver erros<\/summary>/);
  assert.match(el.innerHTML, /<th>Linha<\/th><th>Código<\/th><th>Mensagem<\/th>/);
  assert.match(el.innerHTML, /DATA_INVALIDA<\/td><td>x&lt;y/);
  assert.match(el.innerHTML, /data-ref="sinc.erros" data-valor="2"/);
  assert.match(el.innerHTML, /data-ref="sinc.atrasada" data-valor="0"/);
});
test('ok_com_erros sem avisos: sem "e N aviso"', () => {
  const { el } = montar({ ...base, sincronizacao: { ...ok, status: 'ok_com_erros', erros: 1, erros_lista: [{ linha: 1, codigo: 'A', mensagem: 'b' }] } });
  assert.match(el.innerHTML, /registrou 1 erro</);
  assert.doesNotMatch(el.innerHTML, /aviso\(|e \d+ aviso/);
});
test('atrasada: mais de 6 h', () => {
  const um = { ...base, ultima_atualizacao: '2026-12-15T03:00:00-03:00' }; // 7 h
  let { el } = montar({ ...um, sincronizacao: ok });
  assert.equal(el.hidden, false);
  assert.match(el.innerHTML, /Programação sem atualização desde 15\/12\/2026 03:00\./);
  assert.match(el.innerHTML, /data-ref="sinc.atrasada" data-valor="1"/);
  ({ el } = montar({ ...base, ultima_atualizacao: '2026-12-15T04:00:00-03:00', sincronizacao: ok })); // exatamente 6 h
  assert.equal(el.hidden, true);
});
test('selo de protótipo só com fonte ficticio', () => {
  assert.equal(montar({ ...base, fonte: 'ficticio' }).proto.hidden, false);
  assert.equal(montar({ ...base, fonte: 'supabase' }).proto.hidden, true);
});
