// Tabela genérica ordenável: PAINEL.tabela.render(el, def). Ver contrato em plano/plano.json (T15).
// def = {id, colunas:[{chave, rotulo, tipo:'texto'|'inteiro'|'pct'|'data', ref?, classe?(l), prefixo?(l)}], linhas, total?,
//        ordem:{chave, dir}, busca?:{rotulo, campo}, idLinha?(l), refLinha?(l), refTotal?, aoClicarLinha?(l),
//        aoClicarCelula?{chave: fn(l)}, linhaAtiva?(l), classeLinha?(l), linhaFocavel?:'ref' (tr com tabindex=0 e data-ref), exportar?:{nome, titulo}, ctx? (ctx de render da seção: estado/dados validados, usado na exportação)}
// data-ref de célula numérica = refLinha(l) + '.' + (coluna.ref || coluna.chave); total: refTotal (padrão 'total').
(function () {
  var P = (window.PAINEL = window.PAINEL || {});
  P.secoes = P.secoes || {};

  var estados = {};   // id -> {ordem, busca}
  var visiveis = {};  // id -> linhas visíveis (ordenadas e filtradas)

  function esc(t) { return P.formato.esc(t); }
  function ehNum(v) { return typeof v === 'number' && isFinite(v); }

  function comparar(a, b, tipo, dir) {
    var an = a === null || a === undefined || a === '' || (tipo !== 'texto' && tipo !== 'data' && !ehNum(a));
    var bn = b === null || b === undefined || b === '' || (tipo !== 'texto' && tipo !== 'data' && !ehNum(b));
    if (an || bn) return an && bn ? 0 : an ? 1 : -1; // nulos sempre por último, nos dois sentidos
    var r;
    if (tipo === 'texto') r = String(a).localeCompare(String(b), 'pt-BR', { numeric: true, sensitivity: 'base' });
    else if (tipo === 'data') r = a < b ? -1 : a > b ? 1 : 0;
    else r = a - b;
    return dir === 'desc' ? -r : r;
  }

  function celulaTexto(col, v) {
    if (v === null || v === undefined || v === '') return col.tipo === 'texto' ? '' : '—';
    if (col.tipo === 'inteiro') return P.formato.int(v);
    if (col.tipo === 'pct') return P.formato.pct(v);
    if (col.tipo === 'data') return P.formato.data(v);
    return String(v);
  }

  function render(el, def) {
    var id = def.id;
    var est = estados[id] || (estados[id] = {
      ordem: { chave: def.ordem && def.ordem.chave, dir: (def.ordem && def.ordem.dir) || 'asc' },
      busca: ''
    });
    var colunas = def.colunas;
    var podeExportar = !!(P.exportar && typeof P.exportar.baixar === 'function');

    var html = '<div class="tabela-barra">';
    if (def.busca) {
      html += '<label class="tabela-busca"><span>' + esc(def.busca.rotulo) + '</span>' +
        '<input type="search" autocomplete="off" value="' + esc(est.busca) + '" aria-label="' + esc(def.busca.rotulo) + '"></label>';
    }
    html += '<span class="tabela-contagem" role="status"></span>';
    if (def.exportar) {
      ['CSV', 'XLSX'].forEach(function (f) {
        html += '<button type="button" class="btn-filtro tabela-exportar" data-formato="' + f.toLowerCase() + '"' +
          (podeExportar ? '' : ' disabled title="em construção"') + '>' + f + '</button>';
      });
    }
    html += '</div><div class="tabela-rolagem"></div>';
    el.innerHTML = html;
    var rolagem = el.querySelector('.tabela-rolagem');
    var contagem = el.querySelector('.tabela-contagem');
    var entrada = el.querySelector('.tabela-busca input');

    function filtradas() {
      var lista = def.linhas.slice();
      var q = est.busca.trim().toLowerCase();
      if (def.busca && q) {
        lista = lista.filter(function (l) {
          var v = l[def.busca.campo];
          return v !== null && v !== undefined && String(v).toLowerCase().indexOf(q) !== -1;
        });
      }
      var col = colunas.filter(function (c) { return c.chave === est.ordem.chave; })[0];
      if (col) {
        var idx = new Map();
        lista.forEach(function (l, i) { idx.set(l, i); });
        lista.sort(function (a, b) {
          return comparar(a[col.chave], b[col.chave], col.tipo, est.ordem.dir) || idx.get(a) - idx.get(b);
        });
      }
      return lista;
    }

    function celula(col, l, ehTotal, primeira) {
      var v = l ? l[col.chave] : undefined;
      var cls = [col.tipo === 'texto' ? 'tx' : 'num'];
      var txt;
      if (ehTotal) txt = primeira && col.tipo === 'texto' && (v === undefined || v === null) ? 'Total' : celulaTexto(col, v);
      else txt = celulaTexto(col, v);
      var extra = !ehTotal && col.classe ? col.classe(l) : '';
      if (extra) cls.push(extra);
      var pre = !ehTotal && col.prefixo ? col.prefixo(l) : '';
      var conteudo = (pre ? '<span class="tabela-pre" aria-hidden="true">' + esc(pre) + '</span> ' : '') + esc(txt);
      if (!ehTotal && col.barra && ehNum(v)) { // mini-barra decorativa (0..100); o texto da célula não muda
        var b = col.barra(l, v) || {};
        conteudo = '<span class="mini-barra' + (b.alerta ? ' mini-barra--alerta' : '') + '" aria-hidden="true"><i style="width:' + Math.max(0, Math.min(100, v)) + '%"></i></span>' + conteudo;
      }
      var temClique = !ehTotal && def.aoClicarCelula && def.aoClicarCelula[col.chave];
      if (temClique) conteudo = '<button type="button" class="tabela-celula-link" data-chave="' + esc(col.chave) + '">' + conteudo + '</button>';
      var attrs = '';
      var refBase = ehTotal ? (def.refTotal || 'total') : (def.refLinha ? def.refLinha(l) : null);
      if (col.tipo !== 'texto' && col.tipo !== 'data' && refBase) { // datas não são números conferíveis
        attrs = ' data-ref="' + esc(refBase + '.' + (col.ref || col.chave)) + '" data-valor="' + (ehNum(v) ? String(v) : '') + '"';
      } else if (col.valorCru && refBase && !ehTotal) { // opt-in: texto/data com valor cru (data AAAA-MM-DD) para conferência
        attrs = ' data-ref="' + esc(refBase + '.' + (col.ref || col.chave)) + '" data-valor="' + esc(v === null || v === undefined ? '' : String(v)) + '"';
      }
      return '<' + (ehTotal && primeira ? 'th scope="row"' : 'td') + ' class="' + cls.join(' ') + '"' + attrs + '>' + conteudo + '</' + (ehTotal && primeira ? 'th' : 'td') + '>';
    }

    function desenhar() {
      var lista = filtradas();
      visiveis[id] = lista;
      contagem.textContent = lista.length + (lista.length === 1 ? ' linha' : ' linhas');
      var t = '<table class="tabela"><thead><tr>';
      colunas.forEach(function (c) {
        var ativa = c.chave === est.ordem.chave;
        var aria = ativa ? (est.ordem.dir === 'desc' ? 'descending' : 'ascending') : 'none';
        t += '<th scope="col" class="' + (c.tipo === 'texto' ? 'tx' : 'num') + '" aria-sort="' + aria + '">' +
          '<button type="button" class="tabela-ordenar" data-chave="' + esc(c.chave) + '">' + esc(c.rotulo) +
          '<span class="tabela-seta" aria-hidden="true">' + (ativa ? (est.ordem.dir === 'desc' ? '▼' : '▲') : '') + '</span></button></th>';
      });
      t += '</tr></thead><tbody>';
      lista.forEach(function (l, i) {
        var cl = [];
        if (def.aoClicarLinha) cl.push('clicavel');
        if (def.linhaAtiva && def.linhaAtiva(l)) cl.push('ativa');
        if (def.classeLinha && def.classeLinha(l)) cl.push(def.classeLinha(l));
        t += '<tr data-i="' + i + '"' + (def.idLinha ? ' data-id="' + esc(def.idLinha(l)) + '"' : '') +
          (cl.length ? ' class="' + cl.join(' ') + '"' : '') +
          (def.linhaFocavel ? ' tabindex="0" data-ref="' + esc(def.linhaFocavel) + '"' : '') + '>';
        colunas.forEach(function (c) { t += celula(c, l, false); });
        t += '</tr>';
      });
      if (!lista.length) t += '<tr class="tabela-vazia"><td colspan="' + colunas.length + '">Nenhuma linha.</td></tr>';
      t += '</tbody>';
      if (def.total) {
        t += '<tfoot><tr class="tabela-total">';
        colunas.forEach(function (c, i) { t += celula(c, def.total, true, i === 0); });
        t += '</tr></tfoot>';
      }
      rolagem.innerHTML = t + '</table>';
    }

    rolagem.addEventListener('click', function (ev) {
      var alvo = ev.target;
      var ord = alvo.closest && alvo.closest('.tabela-ordenar');
      if (ord) {
        var ch = ord.getAttribute('data-chave');
        if (est.ordem.chave === ch) est.ordem.dir = est.ordem.dir === 'asc' ? 'desc' : 'asc';
        else est.ordem = { chave: ch, dir: 'asc' };
        desenhar();
        var novo = rolagem.querySelector('.tabela-ordenar[data-chave="' + ch.replace(/"/g, '\\"') + '"]');
        if (novo) novo.focus();
        return;
      }
      var tr = alvo.closest && alvo.closest('tbody tr[data-i]');
      if (!tr) return;
      var l = visiveis[id][Number(tr.getAttribute('data-i'))];
      var cel = alvo.closest('.tabela-celula-link');
      if (cel && def.aoClicarCelula && def.aoClicarCelula[cel.getAttribute('data-chave')]) {
        def.aoClicarCelula[cel.getAttribute('data-chave')](l);
        return;
      }
      if (def.aoClicarLinha) def.aoClicarLinha(l);
    });
    if (entrada) {
      entrada.addEventListener('input', function () { est.busca = entrada.value; desenhar(); });
    }
    Array.prototype.forEach.call(el.querySelectorAll('.tabela-exportar'), function (b) {
      b.addEventListener('click', function () {
        if (P.exportar && typeof P.exportar.baixar === 'function') P.exportar.baixar(b.getAttribute('data-formato'), def, visiveis[id] || [], { busca: est.busca });
      });
    });
    desenhar();
  }

  P.tabela = {
    render: render,
    linhasVisiveis: function (id) { return (visiveis[id] || []).slice(); }
  };
})();
