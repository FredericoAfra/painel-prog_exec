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
    var temMarca = series.some(function (s) { return s.marca; });
    var m = { e: 34, d: 8, t: temMarca ? 26 : 10, b: 30 };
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
      if (s.marca) { // faixa de destaque atrás da coluna (ex.: hoje) com rótulo no topo; sem data-ref
        o += '<rect class="g-marca" x="' + num(m.e + slot * i) + '" y="' + m.t + '" width="' + num(slot) + '" height="' + num(ph) + '"/>';
        o += '<text class="g-marca-rot" x="' + num(cx) + '" y="' + (m.t - 8) + '" text-anchor="middle">' + esc(s.marca) + '</text>';
      }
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

  // Curva suave que passa por todos os pontos sem ultrapassá-los (spline cúbica monotônica, Fritsch–Carlson):
  // não "estoura" abaixo de zero nem acima do máximo entre dois dias.
  function curva(px, py) {
    var n = px.length, d = '';
    if (n === 0) return d;
    d = 'M' + num(px[0]) + ' ' + num(py[0]);
    if (n === 1) return d;
    var dx = [], sec = [], t = [], i;
    for (i = 0; i < n - 1; i++) { dx[i] = px[i + 1] - px[i]; sec[i] = (py[i + 1] - py[i]) / dx[i]; }
    t[0] = sec[0]; t[n - 1] = sec[n - 2];
    for (i = 1; i < n - 1; i++) t[i] = sec[i - 1] * sec[i] <= 0 ? 0 : (sec[i - 1] + sec[i]) / 2;
    for (i = 0; i < n - 1; i++) {
      if (sec[i] === 0) { t[i] = 0; t[i + 1] = 0; continue; }
      var a = t[i] / sec[i], b = t[i + 1] / sec[i], h = a * a + b * b;
      if (h > 9) { var k = 3 / Math.sqrt(h); t[i] = k * a * sec[i]; t[i + 1] = k * b * sec[i]; }
    }
    for (i = 0; i < n - 1; i++) {
      d += ' C' + num(px[i] + dx[i] / 3) + ' ' + num(py[i] + t[i] * dx[i] / 3) + ' ' +
        num(px[i + 1] - dx[i] / 3) + ' ' + num(py[i + 1] - t[i + 1] * dx[i] / 3) + ' ' + num(px[i + 1]) + ' ' + num(py[i + 1]);
    }
    return d;
  }

  // Linhas: series [{codigo, rotulo, cor, pontos:[{rotulo, valor, ref, titulo}]}] com o mesmo nº de pontos (um por dia).
  // opcoes: {titulo (aria), altura, largura, marcaIdx (índice do ponto destacado, ex.: hoje), marcaRot,
  //          dica(i) -> {titulo, linhas:[{rotulo, valor, cor}]} : rótulo que aparece, com a guia tracejada, ao passar o mouse no dia i}
  function linhas(series, opcoes) {
    opcoes = opcoes || {};
    var W = opcoes.largura || 480, H = opcoes.altura || 260;
    var temMarca = opcoes.marcaIdx != null && opcoes.marcaIdx >= 0;
    var m = { e: 34, d: 14, t: temMarca ? 26 : 12, b: 30 };
    var n = series.length ? series[0].pontos.length : 0;
    var max = 0;
    series.forEach(function (s) { s.pontos.forEach(function (p) { if (p.valor > max) max = p.valor; }); });
    var pas = passo(max), topo = Math.max(pas, Math.ceil(max / pas) * pas);
    var pw = W - m.e - m.d, ph = H - m.t - m.b;
    var x = function (i) { return n <= 1 ? m.e + pw / 2 : m.e + (pw * i) / (n - 1); };
    var y = function (v) { return m.t + ph - (v / topo) * ph; };
    var passoR = opcoes.passoRotulo || (n <= 8 ? 1 : n <= 14 ? 2 : n <= 20 ? 3 : 7);
    var tit = opcoes.titulo || 'Gráfico de linhas';
    var o = '<svg class="grafico-svg grafico-linhas" viewBox="0 0 ' + W + ' ' + H + '" width="100%" preserveAspectRatio="xMidYMid meet" role="img" aria-label="' + esc(tit) + '"><title>' + esc(tit) + '</title>';
    for (var v = 0; v <= topo + 1e-9; v += pas) {
      o += '<line class="g-grade" x1="' + m.e + '" x2="' + (W - m.d) + '" y1="' + num(y(v)) + '" y2="' + num(y(v)) + '"/>';
      o += '<text class="g-eixo" x="' + (m.e - 6) + '" y="' + num(y(v) + 4) + '" text-anchor="end">' + v + '</text>';
    }
    if (temMarca) { // linha vertical tracejada no dia destacado (hoje), com rótulo no topo; sem data-ref
      o += '<line class="g-marca-linha" x1="' + num(x(opcoes.marcaIdx)) + '" x2="' + num(x(opcoes.marcaIdx)) + '" y1="' + m.t + '" y2="' + num(y(0)) + '"/>';
      o += '<text class="g-marca-rot" x="' + num(x(opcoes.marcaIdx)) + '" y="' + (m.t - 8) + '" text-anchor="middle">' + esc(opcoes.marcaRot || 'HOJE') + '</text>';
    }
    o += '<line class="g-base" x1="' + m.e + '" x2="' + (W - m.d) + '" y1="' + num(y(0)) + '" y2="' + num(y(0)) + '"/>';
    if (series.length) series[0].pontos.forEach(function (p, i) {
      if (i % passoR === 0) o += '<text class="g-eixo" x="' + num(x(i)) + '" y="' + (H - 10) + '" text-anchor="' + (n > 1 && i === 0 ? 'start' : n > 1 && i === n - 1 ? 'end' : 'middle') + '">' + esc(p.rotulo) + '</text>';
    });
    series.forEach(function (s) {
      var px = s.pontos.map(function (p, i) { return x(i); }), py = s.pontos.map(function (p) { return y(p.valor); });
      o += '<g class="g-linha-grupo" data-serie="' + esc(s.codigo) + '">';
      if (n > 1) o += '<path class="g-linha" d="' + curva(px, py) + '" style="stroke:' + esc(s.cor) + '"/>';
      s.pontos.forEach(function (p, i) {
        o += '<circle class="g-ponto"' + attrs(p) + ' cx="' + num(px[i]) + '" cy="' + num(py[i]) + '" r="' + (n > 14 ? 2.5 : 3.5) + '" style="fill:' + esc(s.cor) + '"/>';
      });
      o += '</g>';
    });
    if (opcoes.dica) { // por último, para ficar por cima: coluna sensível ao mouse + guia tracejada + rótulo
      var slot = n > 1 ? pw / (n - 1) : pw;
      for (var i = 0; i < n; i++) {
        var dc = opcoes.dica(i), cx = x(i), L = [dc.titulo].concat(dc.linhas.map(function (l) { return l.rotulo + ': ' + l.valor; }));
        var tw = Math.ceil(L.reduce(function (a, t) { return Math.max(a, t.length); }, 0) * 7 + 36), th = 14 + L.length * 18;
        var tx = cx + 12 + tw > W - 4 ? cx - 12 - tw : cx + 12, ty = m.t + 6;
        o += '<g class="g-dia" data-dia="' + i + '">';
        o += '<rect class="g-dia-hit" x="' + num(cx - slot / 2) + '" y="' + m.t + '" width="' + num(slot) + '" height="' + num(ph) + '"/>';
        o += '<line class="g-guia" x1="' + num(cx) + '" x2="' + num(cx) + '" y1="' + m.t + '" y2="' + num(y(0)) + '"/>';
        series.forEach(function (s) { o += '<circle class="g-ponto-foco" cx="' + num(cx) + '" cy="' + num(y(s.pontos[i].valor)) + '" r="5" style="fill:' + esc(s.cor) + '"/>'; });
        o += '<g class="g-dica"><rect x="' + num(tx) + '" y="' + ty + '" width="' + tw + '" height="' + th + '" rx="3"/>';
        o += '<text class="g-dica-tit" x="' + num(tx + 10) + '" y="' + (ty + 19) + '">' + esc(dc.titulo) + '</text>';
        dc.linhas.forEach(function (l, j) {
          o += '<rect class="g-dica-cor" x="' + num(tx + 10) + '" y="' + (ty + 29 + j * 18) + '" width="8" height="8" style="fill:' + esc(l.cor) + '"/>';
          o += '<text class="g-dica-txt" x="' + num(tx + 24) + '" y="' + (ty + 37 + j * 18) + '">' + esc(l.rotulo + ': ' + l.valor) + '</text>';
        });
        o += '</g></g>';
      }
    }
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

  P.graficos = { linhas: linhas, barrasEmpilhadas: barrasEmpilhadas, barrasHorizontais: barrasHorizontais, esc: esc };
})();
