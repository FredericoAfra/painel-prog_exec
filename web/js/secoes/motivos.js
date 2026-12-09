// Motivos de não execução (R7): barras da maior para a menor; clique/Enter alterna o filtro mot.
(function () {
  var P = (window.PAINEL = window.PAINEL || {}); P.secoes = P.secoes || {};
  var CHAR = 9.3; // largura estimada de um caractere em unidades do viewBox

  function cortar(t, max) { return t.length > max ? t.slice(0, max - 1) + '…' : t; }

  // barrasHorizontais escala a maior barra até a borda; encolhe as barras (fator k) para caber o texto do valor.
  function encolher(el, rotW, k) {
    Array.prototype.forEach.call(el.querySelectorAll('.g-seg'), function (seg) {
      var w = parseFloat(seg.getAttribute('width')) * k;
      seg.setAttribute('width', Math.round(w * 100) / 100);
      var t = seg.parentNode.querySelector('.g-valor');
      if (t) t.setAttribute('x', Math.round((rotW + w + 6) * 100) / 100);
    });
  }

  function ligar(el, ctx, chave) {
    function agir(alvo) {
      var g = alvo && alvo.closest ? alvo.closest('[data-acao="' + chave + '"]') : null;
      if (g) ctx.acoes.alternarFiltro(chave, g.getAttribute('data-acao-valor'));
    }
    el.onclick = function (e) { agir(e.target); };
    el.onkeydown = function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); agir(e.target); }
    };
  }

  P.secoes.motivos = {
    render: function (el, resultado, ctx) {
      var f = ctx.formato, G = P.graficos;
      var cab = '<h2>Motivos de não execução</h2>';
      var nomes = {};
      (ctx.dados.motivos || []).forEach(function (m) { nomes[m.id] = m.nome; });
      var lista = resultado.motivos || [];
      if (!lista.length) { el.innerHTML = cab + '<div class="estado-vazio">Sem não executadas no filtro</div>'; el.onclick = el.onkeydown = null; return; }
      var ativo = ctx.estado.mot == null ? null : String(ctx.estado.mot);
      var largo = (el.clientWidth || 0) >= 600;
      var W = largo ? 640 : 480, rotW = largo ? 260 : 170, maxRot = Math.floor((rotW - 10) / CHAR);
      var maxTxt = lista.reduce(function (a, m) { return Math.max(a, (f.int(m.qtd) + ' (' + f.pct(m.pct) + ')').length); }, 0);
      var k = Math.max(0.3, 1 - Math.max(0, maxTxt * CHAR - 30) / (W - rotW - 56));
      var itens = lista.map(function (m) {
        var nome = nomes[m.motivo_id] || ('Motivo ' + m.motivo_id);
        var texto = f.int(m.qtd) + ' (' + f.pct(m.pct) + ')';
        return {
          rotulo: cortar(nome, maxRot), valor: m.qtd, texto: texto, ref: 'mot.' + m.motivo_id + '.qtd', valorRef: m.qtd,
          cor: 'var(--st-nao-executada)', clicavel: true, acao: { chave: 'mot', valor: m.motivo_id },
          titulo: nome + ': ' + texto + (String(m.motivo_id) === ativo ? ' (filtro ativo; clique para remover)' : ' (clique para filtrar)')
        };
      });
      var svg = G.barrasHorizontais(itens, { titulo: 'Motivos das não executadas, da maior para a menor quantidade', larguraRotulo: rotW, largura: W });
      el.innerHTML = cab + '<div class="grafico-caixa">' + svg + '</div>';
      encolher(el, rotW, k);
      var gs = el.querySelectorAll('g[data-acao="mot"]');
      Array.prototype.forEach.call(gs, function (g, i) {
        var m = lista[i], on = String(m.motivo_id) === ativo;
        g.setAttribute('aria-pressed', on ? 'true' : 'false');
        if (on) g.classList.add('g-ativo');
        g.insertAdjacentHTML('beforeend', '<desc data-ref="' + G.esc('mot.' + m.motivo_id + '.pct') + '" data-valor="' + G.esc(m.pct == null ? '' : m.pct) + '">' + G.esc(f.pct(m.pct)) + '</desc>');
      });
      ligar(el, ctx, 'mot');
    }
  };
})();
