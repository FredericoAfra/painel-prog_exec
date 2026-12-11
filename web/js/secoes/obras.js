// Tela Obras: uma linha por obra com programação no período/filtros (usa PAINEL.tabela).
// Só mostra o que a programação já permite calcular. Município, dias restantes e % de conclusão estimada
// ainda não existem nos dados: aparecem como "—" e ficam para a importação (F2), conforme combinado.
(function () {
  var P = (window.PAINEL = window.PAINEL || {});
  P.secoes = P.secoes || {};

  function render(el, resultado, ctx) {
    var linhas = (resultado.obras || []).map(function (o) {
      return {
        obra: o.obra, municipio: '—', equipes: o.equipes.join(' · '), programadas: o.programadas, executadas: o.executadas,
        dias: o.dias, ultima_data: o.ultima_data, dias_restantes: '—', conclusao: '—'
      };
    });
    el.innerHTML = '<h2>Obras com programação no período</h2><div class="tabela-corpo"></div>' +
      '<p class="nota-tabela">* A definir na importação de dados (F2): município, prazo restante e avanço da obra ainda não existem na base.</p>';
    var corpo = el.querySelector('.tabela-corpo');
    if (!linhas.length) {
      corpo.innerHTML = '<p class="lista-vazia">Nenhuma obra com programação no filtro</p>';
      return;
    }
    P.tabela.render(corpo, {
      id: 'obras',
      colunas: [
        { chave: 'obra', rotulo: 'Obra', tipo: 'texto' },
        { chave: 'municipio', rotulo: 'Município*', tipo: 'texto', classe: function () { return 'a-definir'; } },
        { chave: 'equipes', rotulo: 'Equipes programadas', tipo: 'texto' },
        { chave: 'programadas', rotulo: 'Programações', tipo: 'inteiro' },
        { chave: 'executadas', rotulo: 'Executadas', tipo: 'inteiro' },
        { chave: 'dias', rotulo: 'Dias com programação', tipo: 'inteiro' },
        { chave: 'ultima_data', rotulo: 'Última programação', tipo: 'data' },
        { chave: 'dias_restantes', rotulo: 'Dias restantes*', tipo: 'texto', classe: function () { return 'a-definir'; } },
        { chave: 'conclusao', rotulo: '% concluída (est.)*', tipo: 'texto', classe: function () { return 'a-definir'; } }
      ],
      linhas: linhas,
      ordem: { chave: 'ultima_data', dir: 'desc' },
      busca: { rotulo: 'Buscar obra', campo: 'obra' },
      idLinha: function (l) { return l.obra; },
      refLinha: function (l) { return 'ob.' + l.obra; },
      linhaFocavel: 'obra',
      exportar: { nome: 'obras', titulo: 'Obras com programação no período' },
      ctx: ctx
    });
  }

  P.secoes.obras = { render: render };
})();
