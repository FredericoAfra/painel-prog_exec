import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { carregar } from './carregar.mjs';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const fx = JSON.parse(fs.readFileSync(path.join(RAIZ, 'testes', 'fixtures', 'pa002_pa003.json'), 'utf8'));

const ctx = carregar(['web/js/formato.js', 'web/js/periodo.js', 'web/js/metricas.js']);
const M = ctx.PAINEL.metricas;

function perto(rot, obtido, esperado) {
  if (esperado === null) return assert.ok(obtido === null, `${rot}: obtido ${obtido}, esperado null`);
  assert.ok(typeof obtido === 'number' && Math.abs(obtido - esperado) <= 1e-9, `${rot}: obtido ${obtido}, esperado ${esperado}`);
}

for (const c of fx.cenarios) {
  test(`fixture PA-002/PA-003, cenário ${c.nome}`, () => {
    const r = JSON.parse(JSON.stringify(M.calcular(fx.dados, c.filtros)));
    const e = c.esperado, n = c.nome;
    // Ranking (D26): ordem, pos, aderência (fração), executadas
    for (const tipo of ['equipes', 'fiscais']) {
      if (!e.ranking[tipo]) continue;
      const got = r.ranking[tipo], exp = e.ranking[tipo];
      assert.equal(got.length, exp.length, `${n}: ranking.${tipo} tamanho`);
      exp.forEach((x, i) => {
        const rot = `${n}: ranking.${tipo}[${i}]`;
        if (tipo === 'equipes') { assert.equal(got[i].equipe, x.equipe, `${rot}.equipe`); assert.equal(got[i].fiscal, x.fiscal, `${rot}.fiscal`); }
        else assert.equal(got[i].fiscal, x.fiscal, `${rot}.fiscal`);
        assert.equal(got[i].pos, x.pos, `${rot}.pos`);
        assert.equal(got[i].executadas, x.executadas, `${rot}.executadas`);
        perto(`${rot}.aderencia`, got[i].aderencia, (x.aderencia[0] / x.aderencia[1]) * 100);
      });
    }
    // Obras (D27)
    assert.deepEqual(r.obras.map((o) => o.obra), e.obras_ordem, `${n}: ordem das obras`);
    for (const o of r.obras) {
      const x = e.obras[o.obra];
      assert.ok(x, `${n}: obra ${o.obra} inesperada`);
      for (const k of ['programadas', 'executadas', 'dias', 'ultima_data', 'dias_restantes', 'municipio']) assert.equal(o[k], x[k], `${n}: obra ${o.obra}.${k}`);
      perto(`${n}: obra ${o.obra}.conclusao`, o.conclusao, x.conclusao);
    }
  });
}
