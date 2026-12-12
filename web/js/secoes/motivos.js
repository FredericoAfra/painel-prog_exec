// Motivos de não execução (R7): barras da maior para a menor; clique/Enter alterna o filtro mot.
(function () {
  var P = (window.PAINEL = window.PAINEL || {}); P.secoes = P.secoes || {};
  var CHAR = 9.3; // largura estimada de um caractere em unidades do viewBox

  // Quebra o rótulo em até 'linhas' linhas de no máximo 'max' caracteres, por palavras; só corta (com …) se não couber nas linhas.
  function quebrar(t, max, linhas) {
    var palavras = String(t).split(/\s+/).filter(Boolean), saida = [], atual = '';
    palavras.forEach(function (p) {
      while (p.length > max) { // palavra maior que a linha: parte
        if (atual) { saida.push(atual); atual = ''; }
        saida.push(p.slice(0, max)); p = p.slice(max);
      }
      if (!atual) atual = p;
      else if ((atual + ' ' + p).length <= max) atual += ' ' + p;
      else { saida.push(atual); atual = p; }
    });
    if (atual) saida.push(atual);
    if (saida.length > linhas) {
      saida = saida.slice(0, linhas);
      var u = saida[linhas - 1];
      saida[linhas - 1] = (u.length >= max ? u.slice(0, max - 1) : u) + '…';
    }
    return saida.length ? saida : [''];
  }

  // Largura (largo/estreito) decidida no render; recalculada ao cruzar o breakpoint. Um único listener por consulta, registrado no carregamento do módulo.
  var consultas = window.matchMedia ? ['(min-width:640px)', '(min-width:1024px)', '(min-width:1280px)'].map(function (q) { return window.matchMedia(q); }) : [];
  var ultimo = null;
  consultas.forEach(function (mq) {
    if (mq.addEventListener) mq.addEventListener('change', function () {
      if (ultimo && ultimo.el.isConnected && ehLargo(ultimo.el) !== ultimo.largo) P.secoes.motivos.render(ultimo.el, ultimo.r, ultimo.c);
    });
  });
  function ehLargo(el) { return (el.clientWidth || 0) >= 600; }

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
    quebrar: quebrar,
    render: function (el, resultado, ctx) {
      var f = ctx.formato, G = P.graficos;
      var cab = '<h2>Motivos de não execução</h2>';
      var nomes = {};
      (ctx.dados.motivos || []).forEach(function (m) { nomes[m.id] = m.nome; });
      var lista = resultado.motivos || [];
      if (!lista.length) { el.innerHTML = cab + '<div class="estado-vazio">Sem não executadas no filtro</div>'; el.onclick = el.onkeydown = null; ultimo = null; return; }
      var ativo = ctx.estado.mot == null ? null : String(ctx.estado.mot);
      var largo = ehLargo(el);
      ultimo = { el: el, r: resultado, c: ctx, largo: largo };
      var W = largo ? 640 : 480, rotW = largo ? 300 : 282, maxRot = Math.floor((rotW - 10) / 7.6); // rótulo a 15px ~7,6 unidades por caractere; texto completo segue em <title> e aria-label
      var maxTxt = lista.reduce(function (a, m) { return Math.max(a, (f.int(m.qtd) + ' (' + f.pct(m.pct) + ')').length); }, 0);
      var k = Math.max(0.3, 1 - Math.max(0, maxTxt * CHAR - 30) / (W - rotW - 56));
      var algumaQuebra = false;
      var itens = lista.map(function (m) {
        var nome = m.motivo_id === 'sj' ? 'Sem justificativa' : (nomes[m.motivo_id] || ('Motivo ' + m.motivo_id));
        var texto = f.int(m.qtd) + ' (' + f.pct(m.pct) + ')';
        var ls = quebrar(nome, maxRot, 2);
        if (ls.length > 1) algumaQuebra = true;
        return {
          rotulo: ls.join(' '), rotuloLinhas: ls, valor: m.qtd, texto: texto, ref: 'mot.' + m.motivo_id + '.qtd', valorRef: m.qtd,
          cor: 'var(--st-nao-executada)', clicavel: true, acao: { chave: 'mot', valor: m.motivo_id },
          titulo: nome + ': ' + texto + (String(m.motivo_id) === ativo ? ' (filtro ativo; clique para remover)' : ' (clique para filtrar)')
        };
      });
      var svg = G.barrasHorizontais(itens, { titulo: 'Motivos das não executadas, da maior para a menor quantidade', larguraRotulo: rotW, largura: W, alturaLinha: algumaQuebra ? 40 : 30 });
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
