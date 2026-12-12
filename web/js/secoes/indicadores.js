// Seção Indicadores: 6 cartões com valor e variação contra o período anterior (R11 provisória).
(function () {
  var P = (window.PAINEL = window.PAINEL || {});
  P.secoes = P.secoes || {};
  var F = P.formato;

  // sobe: 'ok' = subir é bom; 'bad' = subir é ruim; null = neutro.
  var CARTOES = [
    { chave: 'programadas', rotulo: 'Programadas', tipo: 'int', sobe: null },
    { chave: 'executadas', rotulo: 'Executadas', tipo: 'int', sobe: 'ok', st: 'executada' },
    { chave: 'parciais', rotulo: 'Parciais', tipo: 'int', sobe: null, st: 'parcial' },
    { chave: 'nao_executadas', rotulo: 'Não executadas', tipo: 'int', sobe: 'bad', st: 'nao-executada' },
    { chave: 'aderencia', rotulo: 'Aderência', tipo: 'pct', sobe: 'ok' },
    { chave: 'cobertura', rotulo: 'Cobertura de report', tipo: 'pct', sobe: 'ok' }
  ];

  function raw(v) {
    return typeof v === 'number' && isFinite(v) ? String(v) : '';
  }

  function valor(tipo, v) {
    return tipo === 'pct' ? F.pct(v) : F.int(v);
  }

  // R11: sem comparação quando não há Programadas no período anterior ou falta valor.
  function variacao(card, atual, ant, anterior) {
    if (anterior.programadas === 0 || typeof atual !== 'number' || typeof ant !== 'number') {
      return { txt: '—', cls: 'neu' };
    }
    var d = atual - ant;
    var txt = card.tipo === 'pct' ? F.pp(d) : F.dif(d);
    var zero = card.tipo === 'pct' ? Math.round(Math.abs(d) * 10) === 0 : Math.round(d) === 0;
    if (zero || card.sobe === null) return { txt: txt, cls: 'neu' };
    var subiu = d > 0;
    return { txt: txt, cls: subiu === (card.sobe === 'ok') ? 'ok' : 'bad' };
  }

  function cartao(card, ind, anterior, periodoAnt) {
    var atual = ind[card.chave];
    var ant = anterior[card.chave];
    var v = variacao(card, atual, ant, anterior);
    var titulo = periodoAnt.dias && periodoAnt.dias.length
      ? 'vs ' + (periodoAnt.dias.length === 1 ? F.data(periodoAnt.inicio) : F.data(periodoAnt.inicio) + ' a ' + F.data(periodoAnt.fim)) + ' (' + periodoAnt.dias.length + ' dia(s) com atividade): ' + valor(card.tipo, ant)
      : 'sem período anterior com atividade';
    var classes = 'ind-cartao' + (card.st ? ' ind-cartao--' + card.st : '');
    var html = '<article class="' + classes + '">' +
      '<h3 class="ind-rotulo">' + F.esc(card.rotulo) + '</h3>' +
      '<p class="ind-valor" data-ref="ind.' + card.chave + '" data-valor="' + raw(atual) + '">' + valor(card.tipo, atual) + '</p>';

    if (card.chave === 'programadas') {
      var ag = ind.aguardando;
      html += '<p class="ind-ag"' + (ag > 0 ? '' : ' hidden') + '>' +
        '<span data-ref="ind.aguardando" data-valor="' + raw(ag) + '">' + F.int(ag) + '</span> aguardando</p>' +
        '<span hidden data-ref="ind.aguardando.ant" data-valor="' + raw(anterior.aguardando) + '"></span>';
    }
    if (card.chave === 'aderencia') {
      html += '<p class="ind-nota">sem aguardando · regra D9</p>';
    }

    html += '<p class="ind-var">' +
      '<span class="ind-chip ind-chip--' + v.cls + '" title="' + F.esc(titulo) + '" data-ref="ind.' + card.chave + '.ant" data-valor="' + raw(ant) + '">' +
      F.esc(v.txt) + '</span></p>' +
      '</article>';
    return html;
  }

  P.secoes.indicadores = {
    render: function (el, resultado) {
      var ind = resultado.indicadores;
      var anterior = resultado.indicadores_anterior;
      var periodoAnt = resultado.anterior;
      el.innerHTML = CARTOES.map(function (card) {
        return cartao(card, ind, anterior, periodoAnt);
      }).join('');
    }
  };
})();
