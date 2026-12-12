(function () {
  var P = (window.PAINEL = window.PAINEL || {}); P.secoes = P.secoes || {};
  P.secoes.cabecalho = {
    render: function (el, resultado, ctx) {
      var f = ctx.formato, meta = ctx.dados.meta || {};
      var TITULOS = { obras: 'Obras da Programação', ranking: 'Ranking de Aderência' };
      var titulo = TITULOS[ctx.estado.v] || 'Execução da Programação';
      document.title = titulo;
      el.innerHTML =
        '<div class="cabecalho">' +
        '<div><h1 class="cabecalho-titulo">' + f.esc(titulo) + '</h1>' +
        '<p class="cabecalho-periodo" data-ref="periodo">' + f.esc(resultado.periodo.rotulo) + '</p></div>' +
        '<div class="cabecalho-meta">' +
        (meta.aviso ? '<span class="selo-ficticio" data-ref="selo">' + f.esc(meta.aviso) + '</span>' : '') +
        '<span class="cabecalho-atualizacao" data-ref="atualizacao">Última atualização: ' + f.esc(f.dataHora(meta.ultima_atualizacao)) + '</span>' +
        '</div></div>';
    }
  };
})();
