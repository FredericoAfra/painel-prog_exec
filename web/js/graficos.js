// Gráficos em SVG puro (sem biblioteca). Devolvem string SVG com viewBox e width="100%"; a escala vem do contêiner.
(function () {
  var P = (window.PAINEL = window.PAINEL || {}); P.secoes = P.secoes || {};

  function esc(t) {
    return String(t == null ? '' : t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function num(v) { return Math.round(v * 100) / 100; }
  function attrs(o) {
    var s = '';
    if (o.ref != null) s += ' data-ref="' + esc(o.ref) + '"';
    if (o.valor != null) s += ' data-valor="' + esc(o.valor) + '"';
    return s;
  }
  function passo(max) {            // passo "bonito" para ~4 divisões
    if (max <= 4) return 1;
    var bruto = max / 4, mag = Math.pow(10, Math.floor(Math.log(bruto) / Math.LN10)), f = bruto / mag;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * mag;
  }

  // series: [{rotulo, titulo, ref, valor, partes:[{codigo, rotulo, valor, cor, ref}]}]; partes de baixo para cima.
  // opcoes: {titulo (aria), passoRotulo, altura, largura}
  function barrasEmpilhadas(series, opcoes) {
    opcoes = opcoes || {};
    var W = opcoes.largura || 480, H = opcoes.altura || 260;
    var m = { e: 34, d: 8, t: 10, b: 30 };
    var n = series.length;
    var max = 0;
    series.forEach(function (s) {
      var t = s.partes.reduce(function (a, p) { return a + p.valor; }, 0); if (t > max) max = t;
    });
    var pas = passo(max), topo = Math.max(pas, Math.ceil(max / pas) * pas);
    var pw = W - m.e - m.d, ph = H - m.t - m.b, slot = pw / Math.max(n, 1), bw = Math.min(slot * 0.7, W > 600 ? 72 : 36);
    var y = function (v) { return m.t + ph - (v / topo) * ph; };
    var passoR = opcoes.passoRotulo || (n <= 14 ? 1 : n <= 20 ? 2 : 7);
    var o = '<svg class="grafico-svg" viewBox="0 0 ' + W + ' ' + H + '" width="100%" preserveAspectRatio="xMidYMid meet" role="img" aria-label="' + esc(opcoes.titulo || 'Gráfico de barras empilhadas') + '">';
    o += '<title>' + esc(opcoes.titulo || 'Gráfico de barras empilhadas') + '</title>';
    for (var v = 0; v <= topo + 1e-9; v += pas) {
      o += '<line class="g-grade" x1="' + m.e + '" x2="' + (W - m.d) + '" y1="' + num(y(v)) + '" y2="' + num(y(v)) + '"/>';
      o += '<text class="g-eixo" x="' + (m.e - 6) + '" y="' + num(y(v) + 4) + '" text-anchor="end">' + v + '</text>';
    }
    series.forEach(function (s, i) {
      var cx = m.e + slot * i + slot / 2, x0 = cx - bw / 2, acum = 0;
      o += '<g class="g-grupo"' + attrs(s) + '><title>' + esc(s.titulo || s.rotulo) + '</title>';
      s.partes.forEach(function (p) {
        if (!(p.valor > 0)) return;
        var h = (p.valor / topo) * ph, yy = y(acum + p.valor);
        o += '<rect class="g-seg" x="' + num(x0) + '" y="' + num(yy) + '" width="' + num(bw) + '" height="' + num(h) + '" style="fill:' + esc(p.cor) + '"' + attrs(p) + '><title>' + esc(s.rotulo + ' — ' + p.rotulo + ': ' + p.valor) + '</title></rect>';
        acum += p.valor;
      });
      o += '</g>';
      if (i % passoR === 0) o += '<text class="g-eixo" x="' + num(cx) + '" y="' + (H - 10) + '" text-anchor="middle">' + esc(s.rotulo) + '</text>';
    });
    o += '<line class="g-base" x1="' + m.e + '" x2="' + (W - m.d) + '" y1="' + num(y(0)) + '" y2="' + num(y(0)) + '"/>';
    return o + '</svg>';
  }

  // itens: [{rotulo, valor, texto, ref, valorRef, cor, titulo, clicavel, acao:{chave, valor}}]
  function barrasHorizontais(itens, opcoes) {
    opcoes = opcoes || {};
    var W = opcoes.largura || 480, lin = opcoes.alturaLinha || 30, rotW = opcoes.larguraRotulo || 150, valW = 56;
    var H = Math.max(itens.length, 1) * lin + 4;
    var max = itens.reduce(function (a, i) { return i.valor > a ? i.valor : a; }, 0) || 1;
    var area = W - rotW - valW;
    var o = '<svg class="grafico-svg" viewBox="0 0 ' + W + ' ' + H + '" width="100%" preserveAspectRatio="xMidYMin meet" role="img" aria-label="' + esc(opcoes.titulo || 'Gráfico de barras') + '">';
    o += '<title>' + esc(opcoes.titulo || 'Gráfico de barras') + '</title>';
    itens.forEach(function (it, i) {
      var yy = 2 + i * lin, bw = Math.max(it.valor > 0 ? 2 : 0, (it.valor / max) * area);
      var extra = attrs({ ref: it.ref, valor: it.valorRef });
      var a = it.acao || {};
      if (it.clicavel) extra += ' role="button" tabindex="0" data-acao="' + esc(a.chave) + '" data-acao-valor="' + esc(a.valor) + '" aria-label="' + esc(it.titulo || it.rotulo) + '"';
      o += '<g class="g-linha' + (it.clicavel ? ' g-clicavel' : '') + '"' + extra + '><title>' + esc(it.titulo || it.rotulo) + '</title>';
      o += '<rect class="g-hit" x="0" y="' + yy + '" width="' + W + '" height="' + lin + '"/>';
      var ls = it.rotuloLinhas && it.rotuloLinhas.length > 1 ? it.rotuloLinhas : null; // rótulo em várias linhas (tspans), centrado na faixa da barra
      if (ls) {
        var y0 = yy + lin / 2 + 4 - (ls.length - 1) * 7;
        o += '<text class="g-rotulo" x="' + (rotW - 8) + '" y="' + num(y0) + '" text-anchor="end">' + ls.map(function (t, j) {
          return '<tspan x="' + (rotW - 8) + '"' + (j ? ' dy="14"' : '') + '>' + esc(t) + '</tspan>';
        }).join('') + '</text>';
      } else {
        o += '<text class="g-rotulo" x="' + (rotW - 8) + '" y="' + (yy + lin / 2 + 4) + '" text-anchor="end">' + esc(it.rotulo) + '</text>';
      }
      o += '<rect class="g-seg" x="' + rotW + '" y="' + (yy + 5) + '" width="' + num(bw) + '" height="' + (lin - 10) + '" rx="3" style="fill:' + esc(it.cor || 'var(--accent)') + '"/>';
      o += '<text class="g-valor" x="' + num(rotW + bw + 6) + '" y="' + (yy + lin / 2 + 4) + '">' + esc(it.texto != null ? it.texto : it.valor) + '</text></g>';
    });
    return o + '</svg>';
  }

  P.graficos = { barrasEmpilhadas: barrasEmpilhadas, barrasHorizontais: barrasHorizontais, esc: esc };
})();
