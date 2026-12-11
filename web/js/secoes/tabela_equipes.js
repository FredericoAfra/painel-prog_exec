// Tabela por equipe × fiscal (R5, R8). Clique na equipe filtra eq; clique no fiscal filtra fis.
(function () {
  var P = (window.PAINEL = window.PAINEL || {});
  P.secoes = P.secoes || {};

  var COLUNAS = [
    { chave: 'equipe', rotulo: 'Equipe', tipo: 'texto' },
    { chave: 'fiscal', rotulo: 'Fiscal', tipo: 'texto' },
    { chave: 'programadas', rotulo: 'Programadas', tipo: 'inteiro' },
    { chave: 'executadas', rotulo: 'Executadas', tipo: 'inteiro' },
    { chave: 'parciais', rotulo: 'Parciais', tipo: 'inteiro' },
    { chave: 'nao_executadas', rotulo: 'Não executadas', tipo: 'inteiro' },
    { chave: 'sem_retorno', rotulo: 'Sem retorno', tipo: 'inteiro' },
    { chave: 'aderencia', rotulo: 'Aderência %', tipo: 'pct' }
  ];

  function render(el, resultado, ctx) {
    var nomes = {};
    (ctx.dados.fiscais || []).forEach(function (f) { nomes[f.id] = f.nome; });
    var linhas = resultado.equipes.map(function (r) {
      var o = Object.assign({}, r);
      o.fiscal_id = r.fiscal;
      o.fiscal = r.fiscal === 'sem' ? 'Sem fiscal' : (nomes[r.fiscal] || r.fiscal);
      return o;
    });
    el.innerHTML = '<h2>Execução por equipe</h2><div class="tabela-corpo"></div>';
    var refAder = resultado.equipes_total && resultado.equipes_total.aderencia; // média geral: abaixo dela a barra vira alerta
    var cols = COLUNAS.map(function (c) {
      if (c.chave === 'aderencia') {
        return Object.assign({}, c, { barra: function (l, v) { return { alerta: typeof refAder === 'number' && v < refAder }; } });
      }
      if (c.chave !== 'fiscal') return c;
      return Object.assign({}, c, {
        classe: function (l) { return l.fiscal_id === 'sem' ? 'sem-fiscal' : ''; },
        prefixo: function (l) { return l.fiscal_id === 'sem' ? '⚠' : ''; }
      });
    });
    P.tabela.render(el.querySelector('.tabela-corpo'), {
      id: 'equipes',
      colunas: cols,
      linhas: linhas,
      total: resultado.equipes_total,
      ordem: { chave: 'equipe', dir: 'asc' },
      busca: { rotulo: 'Buscar equipe', campo: 'equipe' },
      idLinha: function (l) { return l.equipe + '|' + l.fiscal_id; },
      refLinha: function (l) { return 'eq.' + l.equipe + '|' + l.fiscal_id; },
      refTotal: 'eq.total',
      linhaAtiva: function (l) { return ctx.estado.eq === l.equipe; },
      classeLinha: function (l) { return l.fiscal_id === 'sem' ? 'linha-sem-fiscal' : ''; },
      aoClicarCelula: {
        equipe: function (l) { ctx.acoes.alternarFiltro('eq', l.equipe); },
        fiscal: function (l) { ctx.acoes.alternarFiltro('fis', l.fiscal_id); }
      },
      exportar: { nome: 'equipes', titulo: 'Execução por equipe' },
      ctx: ctx
    });
  }

  P.secoes.tabela_equipes = { render: render };
})();
