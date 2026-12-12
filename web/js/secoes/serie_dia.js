// Programadas x executadas por dia: duas linhas. Executadas = Executada + Parcial (decisão do responsável).
(function () {
  var P = (window.PAINEL = window.PAINEL || {}); P.secoes = P.secoes || {};
  var COR_PROG = 'var(--p-barra)', COR_EXEC = 'var(--st-executada)';

  var mq = window.matchMedia ? window.matchMedia('(min-width:1024px)') : null, ultimo = null;
  if (mq && mq.addEventListener) mq.addEventListener('change', function () {
    if (ultimo && ultimo.el.isConnected) P.secoes.serie_dia.render(ultimo.el, ultimo.r, ultimo.c);
  });

  P.secoes.serie_dia = {
    render: function (el, resultado, ctx) {
      ultimo = { el: el, r: resultado, c: ctx };
      var f = ctx.formato, larga = !!(mq && mq.matches);
      var dias = Object.keys(resultado.status_por_dia).sort();
      var cab = '<h2>Programadas × executadas por dia</h2>';
      var hoje = ctx.dados && ctx.dados.meta && ctx.dados.meta.referencia ? P.periodo.hojeDe(ctx.dados.meta.referencia) : null;
      var prog = [], exec = [], det = [], soma = 0;
      dias.forEach(function (d) {
        var st = resultado.status_por_dia[d], t = 0;
        Object.keys(st).forEach(function (c) { t += st[c] || 0; });
        var e = (st.executada || 0) + (st.parcial || 0);
        soma += t;
        det.push({ dia: d, prog: t, conc: st.executada || 0, parc: st.parcial || 0, exec: e });
        prog.push({ rotulo: f.diaMes(d), valor: t, ref: 'lin.' + d + '.programadas' });
        exec.push({ rotulo: f.diaMes(d), valor: e, ref: 'lin.' + d + '.executadas' });
      });
      if (!dias.length || !soma) { el.innerHTML = cab + '<div class="estado-vazio">Sem dados no filtro</div>'; return; }
      var legenda = '<ul class="legenda"><li><span class="legenda-cor" style="background:' + COR_PROG + '"></span>Programadas</li>' +
        '<li><span class="legenda-cor" style="background:' + COR_EXEC + '"></span>Executadas (concluídas + parciais)</li></ul>';
      el.innerHTML = cab + legenda + '<div class="grafico-caixa">' + P.graficos.linhas([
        { codigo: 'programadas', rotulo: 'Programadas', cor: COR_PROG, pontos: prog },
        { codigo: 'executadas', rotulo: 'Executadas', cor: COR_EXEC, pontos: exec }
      ], {
        largura: larga ? 1200 : 480, altura: larga ? 280 : 240, marcaIdx: dias.indexOf(hoje), marcaRot: 'HOJE',
        dica: function (i) {
          var x = det[i];
          return { titulo: f.data(x.dia), linhas: [
            { rotulo: 'Programadas', valor: x.prog, cor: COR_PROG },
            { rotulo: 'Executadas', valor: x.exec, cor: COR_EXEC },
            { rotulo: 'Concluídas', valor: x.conc, cor: 'var(--p-texto-3)' },
            { rotulo: 'Parciais', valor: x.parc, cor: 'var(--p-texto-3)' }
          ] };
        },
        titulo: 'Programadas e executadas por dia, de ' + f.data(dias[0]) + ' a ' + f.data(dias[dias.length - 1])
      }) + '</div>';
    }
  };
})();
