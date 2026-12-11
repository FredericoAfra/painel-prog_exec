(function () {
  var P = (window.PAINEL = window.PAINEL || {}); P.secoes = P.secoes || {};
  var PERIODOS = [['hoje', 'Hoje'], ['ontem', 'Ontem'], ['semana', 'Semana'], ['mes', 'Mês'], ['pers', 'Personalizado']];
  var ROTULO_CHAVE = { fis: 'Fiscal', eq: 'Equipe', st: 'Status', mot: 'Motivo' };

  function opt(valor, rotulo, atual) {
    var sel = atual !== null && atual !== undefined && String(atual) === String(valor);
    return '<option value="' + P.formato.esc(valor) + '"' + (sel ? ' selected' : '') + '>' + P.formato.esc(rotulo) + '</option>';
  }
  function select(chave, rotulo, todos, itens, atual) {
    return '<label class="filtro-campo"><span>' + rotulo + '</span><select data-filtro="' + chave + '">' +
      opt('', todos, null).replace(' selected', '') + itens.map(function (i) { return opt(i[0], i[1], atual); }).join('') +
      '</select></label>';
  }
  function rotuloDe(chave, valor, op) {
    var lista = chave === 'fis' ? op.fiscais.map(function (x) { return [x.id, x.nome]; })
      : chave === 'eq' ? op.equipes.map(function (x) { return [x, x]; })
      : chave === 'st' ? op.status.map(function (x) { return [x.codigo, x.rotulo]; })
      : op.motivos.map(function (x) { return [x.id, x.nome]; });
    for (var i = 0; i < lista.length; i++) if (String(lista[i][0]) === String(valor)) return lista[i][1];
    return String(valor);
  }

  P.secoes.filtros = {
    render: function (el, resultado, ctx) {
      var f = ctx.formato, e = ctx.estado, a = ctx.acoes;
      var op = P.metricas.opcoes(ctx.dados, e.fis || null);
      var opTodas = P.metricas.opcoes(ctx.dados);
      var hoje = P.periodo.hojeDe(ctx.dados.meta.referencia);
      var per = resultado.periodo;
      var h = '<div class="filtros-periodo" role="group" aria-label="Período">' +
        PERIODOS.map(function (p) {
          return '<button type="button" class="btn-filtro" data-periodo="' + p[0] + '" aria-pressed="' + (per.p === p[0]) + '">' + p[1] + '</button>';
        }).join('') + '</div>';
      if (per.p === 'pers') {
        h += '<div class="filtros-datas"><label class="filtro-campo"><span>De</span><input type="date" data-data="ini" value="' + per.inicio + '" max="' + hoje + '"></label>' +
          '<label class="filtro-campo"><span>Até</span><input type="date" data-data="fim" value="' + per.fim + '" max="' + hoje + '"></label></div>';
      }
      h += '<div class="filtros-selects">' +
        select('fis', 'Fiscal', 'Todos', op.fiscais.map(function (x) { return [x.id, x.nome]; }), e.fis) +
        select('eq', 'Equipe', 'Todas', (e.eq && op.equipes.indexOf(e.eq) < 0 ? op.equipes.concat([e.eq]) : op.equipes).map(function (x) { return [x, x]; }), e.eq) +
        select('st', 'Status', 'Todos', op.status.map(function (x) { return [x.codigo, x.rotulo]; }), e.st) +
        select('mot', 'Motivo', 'Todos', op.motivos.map(function (x) { return [x.id, x.nome]; }), e.mot) +
        '</div>';
      var chips = ['fis', 'eq', 'st', 'mot'].filter(function (k) { return e[k] !== null && e[k] !== undefined; });
      if (chips.length) {
        h += '<div class="filtros-chips">' + chips.map(function (k) {
          return '<span class="chip">' + ROTULO_CHAVE[k] + ': ' + f.esc(rotuloDe(k, e[k], opTodas)) +
            ' <button type="button" class="chip-x" data-remover="' + k + '" aria-label="Remover filtro ' + ROTULO_CHAVE[k] + '">×</button></span>';
        }).join('') + '<button type="button" class="btn-filtro" data-limpar="1">Limpar filtros</button></div>';
      }
      var d = ctx.descartados || [];
      if (d.length) {
        h += '<p class="filtros-aviso" role="note">Filtro ignorado por valor inválido: ' +
          d.map(function (x) { return f.esc(x.chave + '=' + x.valor + ' (' + x.motivo + ')'); }).join('; ') + '</p>';
      }
      el.innerHTML = h;

      el.onclick = function (ev) {
        var t = ev.target.closest ? ev.target.closest('button') : null;
        if (!t) return;
        if (t.dataset.periodo) {
          if (t.dataset.periodo === 'pers') a.definirFiltros({ p: 'pers', ini: per.inicio, fim: per.fim });
          else a.definirFiltros({ p: t.dataset.periodo, ini: null, fim: null });
        } else if (t.dataset.remover) {
          a.definirFiltros(Object.fromEntries([[t.dataset.remover, null]]));
        } else if (t.dataset.limpar) {
          a.limpar();
        }
      };
      el.onchange = function (ev) {
        var t = ev.target;
        if (t.dataset && t.dataset.filtro) {
          var parcial = {}; parcial[t.dataset.filtro] = t.value === '' ? null : t.value;
          a.definirFiltros(parcial);
        } else if (t.dataset && t.dataset.data) {
          var ini = el.querySelector('[data-data="ini"]').value || per.inicio;
          var fim = el.querySelector('[data-data="fim"]').value || per.fim;
          a.definirFiltros({ p: 'pers', ini: ini, fim: fim });
        }
      };
    }
  };
})();
