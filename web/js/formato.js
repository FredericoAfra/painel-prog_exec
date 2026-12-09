// Formatação pt-BR determinística (sem Intl). Namespace PAINEL.formato.
(function () {
  var PAINEL = (window.PAINEL = window.PAINEL || {});
  var MENOS = '\u2212';

  function valido(v) {
    return typeof v === 'number' && isFinite(v);
  }
  function int(n) {
    if (!valido(n)) return '—';
    var s = String(Math.abs(Math.round(n)));
    s = s.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
    return (n < 0 && Math.round(n) !== 0 ? MENOS : '') + s;
  }
  function casa1(v) {
    var r = Math.round(Math.abs(v) * 10) / 10;
    var t = r.toFixed(1).replace('.', ',');
    return { txt: t, zero: r === 0 };
  }
  function num1(v) {
    if (!valido(v)) return '—';
    var c = casa1(v);
    return (v < 0 && !c.zero ? MENOS : '') + c.txt;
  }
  function pct(v) {
    if (!valido(v)) return '—';
    return num1(v) + '%';
  }
  function data(iso) {
    if (!iso) return '—';
    return iso.slice(8, 10) + '/' + iso.slice(5, 7) + '/' + iso.slice(0, 4);
  }
  function dataHora(iso) {
    if (!iso) return '—';
    return data(iso) + ' ' + iso.slice(11, 16);
  }
  function diaMes(iso) {
    if (!iso) return '—';
    return iso.slice(8, 10) + '/' + iso.slice(5, 7);
  }
  function dif(n) {
    if (!valido(n)) return '—';
    var r = Math.round(n);
    if (r > 0) return '+' + int(r);
    if (r < 0) return MENOS + int(-r);
    return '0';
  }
  function pp(v) {
    if (!valido(v)) return '—';
    var c = casa1(v);
    var sinal = c.zero ? '' : v > 0 ? '+' : MENOS;
    return sinal + c.txt + ' p.p.';
  }
  function esc(t) {
    return String(t == null ? '' : t)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  PAINEL.formato = { int: int, pct: pct, num1: num1, data: data, dataHora: dataHora, diaMes: diaMes, dif: dif, pp: pp, esc: esc };
})();
