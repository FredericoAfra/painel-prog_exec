// Estado dos filtros na URL (hash). Puro, sem DOM: app.js liga ao location.hash. Namespace PAINEL.estado.
(function () {
  var PAINEL = (window.PAINEL = window.PAINEL || {});
  var CHAVES = ['p', 'ini', 'fim', 'fis', 'eq', 'st', 'mot', 'det', 'v'];
  var VISTAS = ['obras', 'ranking']; // sem 'v' = tela principal (Execução)
  var PERIODOS = ['hoje', 'ontem', 'semana', 'mes', 'pers'];
  var STATUS = ['executada', 'parcial', 'nao_executada', 'aguardando'];

  function vazio() {
    var e = { p: 'semana' };
    for (var i = 1; i < CHAVES.length; i++) e[CHAVES[i]] = null;
    return e;
  }

  function ler(hash) {
    var e = vazio();
    var texto = String(hash || '').replace(/^#/, '');
    if (!texto) return e;
    texto.split('&').forEach(function (par) {
      var i = par.indexOf('=');
      if (i < 0) return;
      var k = par.slice(0, i);
      if (CHAVES.indexOf(k) < 0) return;
      var v;
      try {
        v = decodeURIComponent(par.slice(i + 1));
      } catch (err) {
        return;
      }
      if (v === '') return;
      e[k] = v;
    });
    if (PERIODOS.indexOf(e.p) < 0) e.p = 'semana';
    if (e.p !== 'pers') {
      e.ini = null;
      e.fim = null;
    }
    if (VISTAS.indexOf(e.v) < 0) e.v = null;
    if (e.mot !== null) {
      var n = Number(e.mot);
      e.mot = e.mot.trim() === 'sj' ? 'sj' : (e.mot.trim() !== '' && isFinite(n) ? n : null); // 'sj' = Sem justificativa (D20)
    }
    return e;
  }

  function escrever(estado) {
    var partes = [];
    CHAVES.forEach(function (k) {
      var v = estado[k];
      if (v === null || v === undefined || v === '') return;
      if ((k === 'ini' || k === 'fim') && estado.p !== 'pers') return;
      partes.push(k + '=' + encodeURIComponent(String(v)));
    });
    return partes.length ? '#' + partes.join('&') : '';
  }

  function alternar(estado, chave, valor) {
    var novo = {};
    CHAVES.forEach(function (k) {
      novo[k] = estado[k] === undefined ? null : estado[k];
    });
    var atual = novo[chave];
    novo[chave] = atual !== null && String(atual) === String(valor) ? null : valor;
    if (chave !== 'det') novo.det = null;
    return novo;
  }

  function limpar(estado) {
    return { p: estado.p, ini: estado.ini === undefined ? null : estado.ini, fim: estado.fim === undefined ? null : estado.fim, fis: null, eq: null, st: null, mot: null, det: null, v: estado.v === undefined ? null : estado.v };
  }

  function dataValida(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s));
    if (!m) return false;
    var d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
    return d.getUTCFullYear() === +m[1] && d.getUTCMonth() === +m[2] - 1 && d.getUTCDate() === +m[3];
  }

  function valido(estado, dados) {
    var descartados = [];
    var limpo = {};
    CHAVES.forEach(function (k) {
      limpo[k] = estado[k] === undefined ? null : estado[k];
    });
    if (limpo.v !== null && VISTAS.indexOf(limpo.v) < 0) descarta('v', 'tela inexistente');
    var fiscais = (dados && dados.fiscais) || [];
    var equipes = (dados && dados.equipes) || [];
    var motivos = (dados && dados.motivos) || [];

    function descarta(chave, motivo) {
      descartados.push({ chave: chave, valor: limpo[chave], motivo: motivo });
      limpo[chave] = null;
    }

    if (limpo.fis !== null && limpo.fis !== 'sem' && !fiscais.some(function (f) { return f.id === limpo.fis; })) {
      descarta('fis', 'fiscal inexistente');
    }
    if (limpo.eq !== null && !equipes.some(function (q) { return q.prefixo === limpo.eq; })) {
      descarta('eq', 'equipe inexistente');
    }
    if (limpo.st !== null && STATUS.indexOf(limpo.st) < 0) {
      descarta('st', 'status inexistente');
    }
    if (limpo.mot !== null && limpo.mot !== 'sj' && !motivos.some(function (m) { return Number(m.id) === Number(limpo.mot); })) {
      descarta('mot', 'motivo inexistente');
    }
    ['ini', 'fim'].forEach(function (k) {
      if (limpo[k] !== null && !dataValida(limpo[k])) descarta(k, 'data inválida');
    });
    // Intervalo personalizado invertido: troca ini/fim para URL e campos coincidirem com o período mostrado.
    var normalizado = false;
    if (limpo.p === 'pers' && limpo.ini !== null && limpo.fim !== null && limpo.ini > limpo.fim) {
      var t = limpo.ini;
      limpo.ini = limpo.fim;
      limpo.fim = t;
      normalizado = true;
    }
    return { estado: limpo, descartados: descartados, normalizado: normalizado };
  }

  PAINEL.estado = { ler: ler, escrever: escrever, alternar: alternar, limpar: limpar, valido: valido };
})();
