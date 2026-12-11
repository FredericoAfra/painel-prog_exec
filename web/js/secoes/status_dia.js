// Status por dia: barras empilhadas com os 5 status nas cores fixas (R3).
(function () {
  var P = (window.PAINEL = window.PAINEL || {}); P.secoes = P.secoes || {};
  var COR = { executada: 'var(--st-executada)', parcial: 'var(--st-parcial)', nao_executada: 'var(--st-nao-executada)', sem_retorno: 'var(--st-sem-retorno)', aguardando: 'var(--st-aguardando)' };
  var ORDEM = ['executada', 'parcial', 'nao_executada', 'sem_retorno', 'aguardando'];

  var mq = window.matchMedia ? window.matchMedia('(min-width:1024px)') : null, ultimo = null;
  if (mq && mq.addEventListener) mq.addEventListener('change', function () {
    if (ultimo && ultimo.el.isConnected) P.secoes.status_dia.render(ultimo.el, ultimo.r, ultimo.c);
  });

  P.secoes.status_dia = {
    render: function (el, resultado, ctx) {
      ultimo = { el: el, r: resultado, c: ctx };
      var larga = !!(mq && mq.matches);
      var f = ctx.formato, rot = P.metricas.ROTULOS, G = P.graficos;
      var dias = Object.keys(resultado.status_por_dia).sort();
      var cab = '<h2>Status por dia</h2>';
      var soma = 0;
      var hoje = ctx.dados && ctx.dados.meta && ctx.dados.meta.referencia ? P.periodo.hojeDe(ctx.dados.meta.referencia) : null;
      var series = dias.map(function (d) {
        var st = resultado.status_por_dia[d], t = 0;
        var partes = ORDEM.map(function (c) {
          var v = st[c] || 0; t += v;
          return { codigo: c, rotulo: rot[c], valor: v, cor: COR[c], ref: 'dia.' + d + '.' + c };
        });
        soma += t;
        return {
          rotulo: f.diaMes(d), ref: 'dia.' + d, valor: t, partes: partes, marca: d === hoje ? 'HOJE' : null,
          titulo: f.data(d) + ' — ' + ORDEM.map(function (c) { return rot[c] + ': ' + (st[c] || 0); }).join('; ')
        };
      });
      if (!dias.length || !soma) { el.innerHTML = cab + '<div class="estado-vazio">Sem dados no filtro</div>'; return; }
      var legenda = '<ul class="legenda">' + ORDEM.map(function (c) {
        return '<li><span class="legenda-cor" style="background:' + COR[c] + '"></span>' + rot[c] + '</li>';
      }).join('') + '</ul>';
      el.innerHTML = cab + legenda + '<div class="grafico-caixa">' +
        G.barrasEmpilhadas(series, { largura: larga ? 960 : 480, altura: larga ? 300 : 260, titulo: 'Status das programações por dia, de ' + f.data(dias[0]) + ' a ' + f.data(dias[dias.length - 1]) }) + '</div>';
    }
  };
})();
