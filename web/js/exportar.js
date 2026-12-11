// Exportação CSV e XLSX das tabelas (T18). PAINEL.exportar.baixar(formato, def, linhasVisiveis, {busca}) é chamado por tabela.js.
// CSV: ';', UTF-8 com BOM, CRLF, decimal com vírgula. XLSX: SheetJS CE local (window.XLSX, web/vendor/sheetjs), sem CDN.
// Segurança: texto que começa com = + - @ TAB CR é neutralizado (CSV: apóstrofo; XLSX: célula do tipo string).
(function () {
  var P = (window.PAINEL = window.PAINEL || {});
  P.secoes = P.secoes || {};

  var ABAS = { equipes: 'Equipes', pendentes: 'Não executadas', fora_programacao: 'Fora da programação' };
  var STATUS_ROTULOS = { executada: 'Executada', parcial: 'Parcial', nao_executada: 'Não executada', aguardando: 'Aguardando' };

  function ehNum(v) { return typeof v === 'number' && isFinite(v); }
  function vazio(v) { return v === null || v === undefined || v === ''; }
  function arred1(v) { return Math.round(v * 10) / 10; }
  function dataBr(iso) { return iso.slice(8, 10) + '/' + iso.slice(5, 7) + '/' + iso.slice(0, 4); }

  function rotuloColuna(c) {
    return c.tipo === 'pct' ? String(c.rotulo).replace(/\s*%\s*$/, '').replace(/\s*\(%\)\s*$/, '') + ' (%)' : c.rotulo;
  }

  function valorCru(col, v) {
    if (vazio(v)) return null;
    if (col.tipo === 'inteiro') return ehNum(v) ? Math.round(v) : null;
    if (col.tipo === 'pct') return ehNum(v) ? arred1(v) : null;
    if (col.tipo === 'data') return dataBr(String(v));
    return String(v);
  }

  // (a) {nome, titulo, cabecalho, tipos, linhas, temTotal}: exatamente as linhas visíveis + total (se houver).
  function dados(def, linhas) {
    var cols = def.colunas;
    var saida = (linhas || []).map(function (l) {
      return cols.map(function (c) { return valorCru(c, l[c.chave]); });
    });
    if (def.total) {
      saida.push(cols.map(function (c, i) {
        var v = valorCru(c, def.total[c.chave]);
        return v === null && i === 0 && c.tipo === 'texto' ? 'Total' : v;
      }));
    }
    var ex = def.exportar || {};
    return {
      nome: ex.nome || def.id || 'tabela',
      titulo: ex.titulo || '',
      cabecalho: cols.map(rotuloColuna),
      tipos: cols.map(function (c) { return c.tipo; }),
      linhas: saida,
      temTotal: !!def.total
    };
  }

  // ---- CSV ----
  function neutralizar(t) { return /^[\s\x00-\x1f]*[=+\-@]|^[\t\r]/.test(t) ? "'" + t : t; }

  function campoCsv(v, tipo) {
    if (v === null || v === undefined) return '';
    var t;
    if (typeof v === 'number') {
      t = tipo === 'pct' ? v.toFixed(1).replace('.', ',') : String(v).replace('.', ',');
      return t; // número nunca vira fórmula
    }
    t = neutralizar(String(v));
    if (/[;"\r\n]/.test(t)) t = '"' + t.replace(/"/g, '""') + '"';
    return t;
  }

  // (b) string: BOM + linhas separadas por CRLF.
  function csv(tab) {
    var linhas = [tab.cabecalho.map(function (c) { return campoCsv(c, 'texto'); }).join(';')];
    tab.linhas.forEach(function (l) {
      linhas.push(l.map(function (v, i) { return campoCsv(v, tab.tipos[i]); }).join(';'));
    });
    return '﻿' + linhas.join('\r\n') + '\r\n';
  }

  // ---- XLSX ----
  function nomeAba(tab) {
    var n = ABAS[tab.nome] || tab.titulo || tab.nome || 'Tabela';
    n = String(n).replace(/[\\\/?*\[\]:]/g, ' ').replace(/^'+|'+$/g, '').trim().slice(0, 31);
    return n || 'Tabela';
  }

  function celula(v, tipo) {
    if (v === null || v === undefined) return { t: 'z' };
    if (typeof v === 'number') return tipo === 'pct' ? { t: 'n', v: v, z: '0.0' } : { t: 'n', v: v, z: '0' };
    return { t: 's', v: String(v) }; // sempre string: '=1+1' vira texto, não fórmula
  }

  function aba(XLSX, cabecalho, linhas, tipos, negritoCabecalho) {
    var ws = {};
    var larg = cabecalho.map(function (c) { return String(c).length; });
    function por(r, c, cel) { ws[XLSX.utils.encode_cell({ r: r, c: c })] = cel; }
    cabecalho.forEach(function (h, c) {
      var cel = { t: 's', v: String(h) };
      if (negritoCabecalho) cel.s = { font: { bold: true } };
      por(0, c, cel);
    });
    linhas.forEach(function (l, r) {
      l.forEach(function (v, c) {
        por(r + 1, c, celula(v, tipos ? tipos[c] : 'texto'));
        var n = v === null || v === undefined ? 0 : String(v).length;
        if (n > larg[c]) larg[c] = n;
      });
    });
    ws['!ref'] = XLSX.utils.encode_range({ s: { r: 0, c: 0 }, e: { r: linhas.length, c: Math.max(cabecalho.length - 1, 0) } });
    ws['!cols'] = larg.map(function (n) { return { wch: Math.min(Math.max(n + 2, 8), 60) }; });
    return ws;
  }

  // (c) workbook SheetJS: aba da tabela + aba 'Filtros'. filtrosTexto = [[campo, valor], ...].
  function xlsx(tab, filtrosTexto) {
    var XLSX = window.XLSX;
    if (!XLSX || !XLSX.utils) throw new Error('Biblioteca XLSX não carregada');
    var wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, aba(XLSX, tab.cabecalho, tab.linhas, tab.tipos, true), nomeAba(tab));
    var texto = (filtrosTexto || []).map(function (p) { return [p[0], p[1] === null || p[1] === undefined ? '' : String(p[1])]; });
    XLSX.utils.book_append_sheet(wb, aba(XLSX, ['Filtro', 'Valor'], texto, null, true), 'Filtros');
    return wb;
  }

  // ---- contexto (período, filtros): vem só do ctx de render das seções (dados e estado já validados em app.js); sem ler window nem hash ----
  function contexto(ctx) {
    return { estado: (ctx && ctx.estado) || {}, dados: (ctx && ctx.dados) || null };
  }

  function filtrosTexto(ctx, busca) {
    var c = contexto(ctx);
    var e = c.estado || {};
    var d = c.dados || {};
    var ref = d.meta && d.meta.referencia;
    var per = ref && P.periodo ? P.periodo.resolver(e, ref) : null;
    function nomeDe(lista, id) {
      var r = (lista || []).filter(function (x) { return String(x.id) === String(id); })[0];
      return r ? r.nome : id;
    }
    var st = P.metricas && P.metricas.ROTULOS ? P.metricas.ROTULOS : STATUS_ROTULOS;
    var linhas = [['Período', per ? dataBr(per.inicio) + ' a ' + dataBr(per.fim) : 'Todos']];
    linhas.push(['Fiscal', e.fis ? (e.fis === 'sem' ? 'Sem fiscal' : nomeDe(d.fiscais, e.fis)) : 'Todos']);
    linhas.push(['Equipe', e.eq || 'Todas']);
    linhas.push(['Status', e.st ? (st[e.st] || e.st) : 'Todos']);
    linhas.push(['Motivo', e.mot ? (String(e.mot) === 'sj' ? 'Sem justificativa' : nomeDe(d.motivos, e.mot)) : 'Todos']);
    linhas.push(['Busca', busca === null || busca === undefined ? '' : String(busca)]);
    linhas.push(['Data de referência', ref ? dataBr(ref) : '']);
    if (d.meta && d.meta.fonte === 'ficticio') linhas.push(['Dados fictícios', 'Sim']);
    return linhas;
  }

  function nomeArquivo(nome, ctx, ext) {
    var c = contexto(ctx);
    var ref = c.dados && c.dados.meta && c.dados.meta.referencia;
    var partes = ['execucao', nome];
    if (ref && P.periodo) {
      var per = P.periodo.resolver(c.estado || {}, ref);
      partes.push(per.inicio, 'a', per.fim);
    }
    return partes.join('_').replace(/[^A-Za-z0-9._-]+/g, '-') + '.' + ext;
  }

  function salvar(blob, arquivo) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = arquivo;
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { document.body.removeChild(a); URL.revokeObjectURL(url); }, 1000);
  }

  // (d) formato 'csv' | 'xlsx'; def = definição da tabela (def.ctx = ctx de render da seção); linhas = linhas visíveis
  // (filtradas e ordenadas); opc = {busca} com o texto de busca atual da tabela (estado vive em tabela.js).
  function baixar(formato, def, linhas, opc) {
    var ctx = def && def.ctx;
    var busca = opc && opc.busca;
    var tab = dados(def, linhas);
    var f = String(formato).toLowerCase();
    if (f === 'csv') {
      salvar(new Blob([csv(tab)], { type: 'text/csv;charset=utf-8' }), nomeArquivo(tab.nome, ctx, 'csv'));
    } else if (f === 'xlsx') {
      var buf = window.XLSX.write(xlsx(tab, filtrosTexto(ctx, busca)), { bookType: 'xlsx', type: 'array' });
      salvar(new Blob([buf], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }), nomeArquivo(tab.nome, ctx, 'xlsx'));
    } else {
      throw new Error('Formato de exportação desconhecido: ' + formato);
    }
  }

  P.exportar = { dados: dados, csv: csv, xlsx: xlsx, filtrosTexto: filtrosTexto, nomeArquivo: nomeArquivo, baixar: baixar };
})();
