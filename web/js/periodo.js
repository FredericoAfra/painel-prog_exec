// Períodos e período anterior (R11, D20). Só strings 'AAAA-MM-DD'; aritmética em UTC.
(function () {
  var PAINEL = (window.PAINEL = window.PAINEL || {});
  var DIA = 86400000;

  function paraMs(iso) {
    return Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10));
  }
  function deMs(ms) {
    return new Date(ms).toISOString().slice(0, 10);
  }
  function soma(iso, n) {
    return deMs(paraMs(iso) + n * DIA);
  }
  function diasEntre(ini, fim) {
    return Math.round((paraMs(fim) - paraMs(ini)) / DIA);
  }
  function ultimoDiaMes(ano, mes) {
    return new Date(Date.UTC(ano, mes, 0)).getUTCDate(); // mes 1-12
  }
  function dd(n) {
    return (n < 10 ? '0' : '') + n;
  }
  function br(iso) {
    return iso.slice(8, 10) + '/' + iso.slice(5, 7) + '/' + iso.slice(0, 4);
  }

  function hojeDe(referenciaISO) {
    return referenciaISO.slice(0, 10);
  }

  function resolver(filtros, referenciaISO) {
    filtros = filtros || {};
    var hoje = hojeDe(referenciaISO);
    var p = filtros.p || 'hoje';
    var inicio, fim, rotulo;
    if (p === 'ontem') {
      inicio = fim = soma(hoje, -1);
      rotulo = 'Ontem ' + br(inicio);
    } else if (p === 'semana') {
      var dow = new Date(paraMs(hoje)).getUTCDay(); // 0=dom
      inicio = soma(hoje, -((dow + 6) % 7));
      fim = hoje;
      rotulo = 'Semana ' + br(inicio) + ' a ' + br(fim);
    } else if (p === 'mes') {
      inicio = hoje.slice(0, 8) + '01';
      fim = hoje;
      rotulo = 'Mês ' + br(inicio) + ' a ' + br(fim);
    } else if (p === 'pers') {
      var a = filtros.ini || hoje;
      var b = filtros.fim || hoje;
      if (a > b) { var t = a; a = b; b = t; }
      if (b > hoje) b = hoje;
      if (a > b) a = b;
      inicio = a;
      fim = b;
      rotulo = inicio === fim ? br(inicio) : br(inicio) + ' a ' + br(fim);
    } else {
      p = 'hoje';
      inicio = fim = hoje;
      rotulo = 'Hoje ' + br(hoje);
    }
    return { p: p, inicio: inicio, fim: fim, rotulo: rotulo };
  }

  // R11 (D20): o período anterior só tem dias com atividade (programação ou apontamento), nunca dias vazios.
  // 'ativos' = datas ISO ordenadas com atividade, até a data de referência (ver PAINEL.metricas.diasAtivos).
  //  hoje/ontem: o último dia com atividade antes do dia.
  //  semana (seg–dom) / mês: os primeiros N dias com atividade da semana / do mês anterior, N = dias com atividade
  //    do período atual. personalizado: os N dias com atividade imediatamente antes do início.
  // Devolve { inicio, fim, dias } (inicio/fim null se não houver dias).
  function anterior(periodo, ativos) {
    var p = periodo.p, ini = periodo.inicio, fim = periodo.fim;
    ativos = ativos || [];
    var n = ativos.filter(function (a) { return a >= ini && a <= fim; }).length;
    var antes = ativos.filter(function (a) { return a < ini; });
    var lista;
    if (p === 'hoje' || p === 'ontem') {
      lista = antes.slice(-1);
    } else if (p === 'semana') {
      var ini7 = soma(ini, -7);
      lista = antes.filter(function (a) { return a >= ini7; }).slice(0, n);
    } else if (p === 'mes') {
      var ultimo = soma(ini, -1), primeiro = ultimo.slice(0, 8) + '01';
      lista = antes.filter(function (a) { return a >= primeiro; }).slice(0, n);
    } else {
      lista = n ? antes.slice(Math.max(antes.length - n, 0)) : [];
    }
    return { inicio: lista.length ? lista[0] : null, fim: lista.length ? lista[lista.length - 1] : null, dias: lista };
  }

  function dias(inicio, fim) {
    var lista = [];
    for (var d = inicio; d <= fim; d = soma(d, 1)) lista.push(d);
    return lista;
  }

  PAINEL.periodo = { hojeDe: hojeDe, resolver: resolver, anterior: anterior, dias: dias };
})();
