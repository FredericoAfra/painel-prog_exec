// Tela Ranking: fiscais e equipes ordenados pela aderência (regra provisória D9). Empate divide a posição.
// Clique/Enter numa linha filtra por aquele fiscal/equipe (mesmo comportamento dos gráficos da tela principal).
(function () {
  var P = (window.PAINEL = window.PAINEL || {});
  P.secoes = P.secoes || {};

  function pos2(n) { return n == null ? '—' : (n < 10 ? '0' : '') + n; }

  // itens: [{pos, nome, aderencia, programadas, ref, acao, valorAcao, ativo, sem}]
  function lista(itens, media, f) {
    return '<ol class="rk-lista">' + itens.map(function (it) {
      var ader = it.aderencia;
      var largura = ader == null ? 0 : Math.max(0, Math.min(100, ader));
      var abaixo = ader != null && typeof media === 'number' && ader < media;
      return '<li><button type="button" class="rk-linha' + (it.ativo ? ' ativo' : '') + '" data-acao="' + f.esc(it.acao) + '" data-acao-valor="' + f.esc(it.valorAcao) + '"' +
        ' aria-pressed="' + (it.ativo ? 'true' : 'false') + '" title="' + f.esc(it.titulo) + '">' +
        '<span class="rk-pos" data-ref="' + f.esc(it.ref) + '.pos" data-valor="' + (it.pos == null ? '' : it.pos) + '">' + pos2(it.pos) + '</span>' +
        '<span class="rk-nome">' + f.esc(it.nome) + (it.extra ? ' <small>' + f.esc(it.extra) + '</small>' : '') + '</span>' +
        '<span class="rk-barra' + (abaixo ? ' rk-barra--alerta' : '') + '" aria-hidden="true"><i style="width:' + largura + '%"></i>' +
        (typeof media === 'number' ? '<u style="left:' + Math.max(0, Math.min(100, media)) + '%"></u>' : '') + '</span>' +
        '<span class="rk-valor" data-ref="' + f.esc(it.ref) + '.aderencia" data-valor="' + (ader == null ? '' : ader) + '">' + f.pct(ader) + '</span>' +
        '<span class="rk-prog"><span data-ref="' + f.esc(it.ref) + '.programadas" data-valor="' + it.programadas + '">' + f.int(it.programadas) + '</span> prog. · <span data-ref="' + f.esc(it.ref) + '.executadas" data-valor="' + (it.executadas == null ? '' : it.executadas) + '">' + f.int(it.executadas) + '</span> exec.</span>' +
        '</button></li>';
    }).join('') + '</ol>';
  }

  function render(el, resultado, ctx) {
    var f = ctx.formato, rk = resultado.ranking || { fiscais: [], equipes: [], sem_fiscal: null };
    var media = resultado.indicadores.aderencia;
    var nomes = {};
    (ctx.dados.fiscais || []).forEach(function (x) { nomes[x.id] = x.nome; });
    if (!rk.fiscais.length && !rk.equipes.length) {
      el.innerHTML = '<h2>Ranking por aderência</h2><div class="estado-vazio">Sem programadas no filtro</div>';
      el.onclick = null;
      return;
    }
    var fis = rk.fiscais.map(function (r) {
      return { pos: r.pos, nome: nomes[r.fiscal] || r.fiscal, aderencia: r.aderencia, programadas: r.programadas, executadas: r.executadas, ref: 'rk.fis.' + r.fiscal,
        acao: 'fis', valorAcao: r.fiscal, ativo: ctx.estado.fis === r.fiscal, titulo: (nomes[r.fiscal] || r.fiscal) + ': aderência ' + f.pct(r.aderencia) + ' (clique para filtrar)' };
    });
    var eqs = rk.equipes.map(function (r) {
      var fnome = r.fiscal === 'sem' ? 'Sem fiscal' : (nomes[r.fiscal] || r.fiscal);
      return { pos: r.pos, nome: r.equipe, extra: fnome, aderencia: r.aderencia, programadas: r.programadas, executadas: r.executadas, ref: 'rk.eq.' + r.equipe + '|' + r.fiscal,
        acao: 'eq', valorAcao: r.equipe, ativo: ctx.estado.eq === r.equipe, titulo: r.equipe + ' (' + fnome + '): aderência ' + f.pct(r.aderencia) + ' (clique para filtrar)' };
    });
    var sem = rk.sem_fiscal;
    var semHtml = sem
      ? '<p class="rk-sem" role="note">! Sem fiscal vigente: <b data-ref="rk.sem.aderencia" data-valor="' + (sem.aderencia == null ? '' : sem.aderencia) + '">' + f.pct(sem.aderencia) + '</b> · ' +
        '<span data-ref="rk.sem.programadas" data-valor="' + sem.programadas + '">' + f.int(sem.programadas) + '</span> prog. (fora do ranking)</p>'
      : '';
    var legenda = '<p class="rk-legenda">Traço na barra: aderência geral do período (' + f.pct(media) + '). Vermelho: abaixo dela. Empate: mesma aderência e mesmas executadas.</p>';
    el.innerHTML = '<div class="rk-painel"><h2>Ranking de fiscais</h2>' + lista(fis, media, f) + semHtml + legenda + '</div>' +
      '<div class="rk-painel"><h2>Ranking de equipes</h2>' + lista(eqs, media, f) + '</div>';

    function agir(alvo) {
      var b = alvo && alvo.closest ? alvo.closest('[data-acao]') : null;
      if (b) ctx.acoes.alternarFiltro(b.getAttribute('data-acao'), b.getAttribute('data-acao-valor'));
    }
    el.onclick = function (e) { agir(e.target); };
  }

  P.secoes.ranking = { render: render };
})();
