// Aderência por fiscal (R5, R8): barras na ordem do resultado; clique/Enter alterna o filtro fis.
(function () {
  var P = (window.PAINEL = window.PAINEL || {}); P.secoes = P.secoes || {};

  // barrasHorizontais escala a maior barra até a borda; encolhe as barras (fator k) para caber o texto do valor.
  function encolher(el, rotW, k) {
    Array.prototype.forEach.call(el.querySelectorAll('.g-seg'), function (seg) {
      var w = parseFloat(seg.getAttribute('width')) * k;
      seg.setAttribute('width', Math.round(w * 100) / 100);
      var t = seg.parentNode.querySelector('.g-valor');
      if (t) t.setAttribute('x', Math.round((rotW + w + 6) * 100) / 100);
    });
  }

  // Largura decidida no render; recalculada ao cruzar o breakpoint. Um único listener por consulta, registrado no carregamento do módulo.
  var consultas = window.matchMedia ? ['(min-width:640px)', '(min-width:1024px)', '(min-width:1280px)'].map(function (q) { return window.matchMedia(q); }) : [];
  var ultimo = null;
  consultas.forEach(function (mq) {
    if (mq.addEventListener) mq.addEventListener('change', function () {
      if (ultimo && ultimo.el.isConnected && ehLargo(ultimo.el) !== ultimo.largo) P.secoes.aderencia_fiscal.render(ultimo.el, ultimo.r, ultimo.c);
    });
  });
  function ehLargo(el) { return (el.clientWidth || 0) >= 600; }

  function ligar(el, ctx) {
    function agir(alvo) {
      var g = alvo && alvo.closest ? alvo.closest('[data-acao="fis"]') : null;
      if (g) ctx.acoes.alternarFiltro('fis', g.getAttribute('data-acao-valor'));
    }
    el.onclick = function (e) { agir(e.target); };
    el.onkeydown = function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); agir(e.target); }
    };
  }

  P.secoes.aderencia_fiscal = {
    render: function (el, resultado, ctx) {
      var f = ctx.formato, G = P.graficos;
      var cab = '<h2>Aderência por fiscal</h2>';
      var lista = resultado.aderencia_fiscal || [];
      if (!lista.length) { el.innerHTML = cab + '<div class="estado-vazio">Sem programadas no filtro</div>'; el.onclick = el.onkeydown = null; ultimo = null; return; }
      var nomes = {};
      (ctx.dados.fiscais || []).forEach(function (x) { nomes[x.id] = x.nome; });
      var ativo = ctx.estado.fis == null ? null : String(ctx.estado.fis);
      var temSem = false;
      var largo = ehLargo(el);
      ultimo = { el: el, r: resultado, c: ctx, largo: largo };
      var W = largo ? 640 : 480, rotW = largo ? 150 : 125, CHAR = 9.3;
      var maxTxt = lista.reduce(function (a, r) { return Math.max(a, (f.pct(r.aderencia) + ' · ' + f.int(r.programadas) + ' prog.').length); }, 0);
      var k = Math.max(0.3, 1 - Math.max(0, maxTxt * CHAR - 30) / (W - rotW - 56));
      var itens = lista.map(function (r) {
        var sem = r.fiscal === 'sem';
        if (sem) temSem = true;
        var nome = sem ? 'Sem fiscal' : (nomes[r.fiscal] || r.fiscal);
        var texto = f.pct(r.aderencia) + ' · ' + f.int(r.programadas) + ' prog.';
        return {
          rotulo: sem ? '! ' + nome : nome, valor: (r.aderencia || 0), texto: texto,
          ref: 'fis.' + r.fiscal + '.aderencia', valorRef: r.aderencia == null ? '' : r.aderencia,
          cor: sem ? 'var(--warn)' : 'var(--accent)', clicavel: true, acao: { chave: 'fis', valor: r.fiscal },
          titulo: nome + ': aderência ' + f.pct(r.aderencia) + ', ' + f.int(r.programadas) + ' programadas' + (sem ? ' (equipe sem fiscal vigente)' : '') +
            (r.fiscal === ativo ? ' (filtro ativo; clique para remover)' : ' (clique para filtrar)')
        };
      });
      var svg = G.barrasHorizontais(itens, { titulo: 'Aderência por fiscal, da maior para a menor', larguraRotulo: rotW, largura: W });
      el.innerHTML = cab + '<div class="grafico-caixa">' + svg + '</div>' +
        (temSem ? '<p class="alerta-sem-fiscal"><span class="alerta-icone" aria-hidden="true">!</span> Sem fiscal: equipe sem fiscal vigente</p>' : '');
      encolher(el, rotW, k);
      var gs = el.querySelectorAll('g[data-acao="fis"]');
      Array.prototype.forEach.call(gs, function (g, i) {
        var r = lista[i], on = r.fiscal === ativo;
        g.setAttribute('aria-pressed', on ? 'true' : 'false');
        if (on) g.classList.add('g-ativo');
        if (r.fiscal === 'sem') g.classList.add('g-alerta');
        g.insertAdjacentHTML('beforeend', '<desc data-ref="' + G.esc('fis.' + r.fiscal + '.programadas') + '" data-valor="' + G.esc(r.programadas) + '">' + G.esc(r.programadas) + ' programadas</desc>');
      });
      ligar(el, ctx);
    }
  };
})();
