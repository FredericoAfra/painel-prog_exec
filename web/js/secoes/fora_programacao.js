// Lista "Executadas fora da programação" (R9): <details id=sec-fora> recolhido por padrão.
(function () {
  var P = (window.PAINEL = window.PAINEL || {});
  P.secoes = P.secoes || {};

  function render(el, resultado, ctx) {
    var L = P.secoes._lista;
    var fiscais = {};
    (ctx.dados.fiscais || []).forEach(function (f) { fiscais[f.id] = f.nome; });
    var linhas = resultado.fora_programacao.map(function (l) {
      return {
        id: l.id, data: l.data, equipe: l.equipe, fiscal: l.fiscal ? (fiscais[l.fiscal] || l.fiscal) : 'Sem fiscal',
        obra: l.obra, status: l.status, trecho: l.report ? L.trecho(l.report.texto) : ''
      };
    });
    el.innerHTML = '<summary>Executadas fora da programação (' + linhas.length + ')</summary><div class="tabela-corpo"></div>';
    var corpo = el.querySelector('.tabela-corpo');
    if (!linhas.length) {
      corpo.innerHTML = '<p class="lista-vazia">Nenhuma no filtro</p>';
      return;
    }
    P.tabela.render(corpo, {
      id: 'fora_programacao',
      colunas: [
        { chave: 'data', rotulo: 'Data', tipo: 'data' },
        { chave: 'equipe', rotulo: 'Equipe', tipo: 'texto' },
        { chave: 'fiscal', rotulo: 'Fiscal', tipo: 'texto' },
        { chave: 'obra', rotulo: 'Obra', tipo: 'texto' },
        { chave: 'status', rotulo: 'Status', tipo: 'texto',
          classe: function (l) { return 'selo-st st-' + L.CODIGOS[l.status]; },
          prefixo: function (l) { return L.MARCAS[l.status]; } },
        { chave: 'trecho', rotulo: 'Trecho do report', tipo: 'texto', classe: function () { return 'trecho'; } }
      ],
      linhas: linhas,
      ordem: { chave: 'data', dir: 'desc' },
      idLinha: function (l) { return l.id; },
      aoClicarLinha: function (l) { ctx.acoes.abrirDetalhe(l.id); },
      linhaFocavel: 'fora',
      exportar: { nome: 'fora_programacao', titulo: 'Executadas fora da programação' },
      ctx: ctx
    });
    L.ligar(corpo, 'fora', ctx.acoes.abrirDetalhe);
    L.devolverFoco(el, 'fora', ctx.estado);
  }

  P.secoes.fora_programacao = { render: render };
})();
