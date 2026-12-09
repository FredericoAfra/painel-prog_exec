// Períodos e período anterior (R11 provisória). Só strings 'AAAA-MM-DD'; aritmética em UTC.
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

  function anterior(periodo) {
    var p = periodo.p, ini = periodo.inicio, fim = periodo.fim;
    if (p === 'hoje' || p === 'ontem') {
      var d = soma(ini, -1);
      return { inicio: d, fim: d };
    }
    if (p === 'semana') {
      return { inicio: soma(ini, -7), fim: soma(fim, -7) };
    }
    if (p === 'mes') {
      var ano = +ini.slice(0, 4), mes = +ini.slice(5, 7);
      var pa = mes === 1 ? ano - 1 : ano, pm = mes === 1 ? 12 : mes - 1;
      var dFim = Math.min(+fim.slice(8, 10), ultimoDiaMes(pa, pm));
      var pref = pa + '-' + dd(pm) + '-';
      return { inicio: pref + '01', fim: pref + dd(dFim) };
    }
    var n = diasEntre(ini, fim) + 1;
    return { inicio: soma(ini, -n), fim: soma(ini, -1) };
  }

  function dias(inicio, fim) {
    var lista = [];
    for (var d = inicio; d <= fim; d = soma(d, 1)) lista.push(d);
    return lista;
  }

  PAINEL.periodo = { hojeDe: hojeDe, resolver: resolver, anterior: anterior, dias: dias };
})();
