// Orquestração: carrega dados, lê o hash, calcula e chama render() de cada seção. Ações só mudam location.hash.
(function () {
  var P = (window.PAINEL = window.PAINEL || {});
  P.secoes = P.secoes || {};

  var ORDEM = ['sincronizacao', 'cabecalho', 'filtros', 'indicadores', 'status_dia', 'motivos', 'aderencia_fiscal', 'serie_dia', 'pendentes', 'fora_programacao', 'obras', 'ranking'];
  var ELEMENTOS = {
    sincronizacao: 'sec-sincronizacao', cabecalho: 'sec-cabecalho', filtros: 'sec-filtros', indicadores: 'sec-indicadores', status_dia: 'sec-status-dia',
    motivos: 'sec-motivos', aderencia_fiscal: 'sec-aderencia-fiscal', serie_dia: 'sec-serie',
    pendentes: 'sec-pendentes', fora_programacao: 'sec-fora', obras: 'sec-obras', ranking: 'sec-ranking'
  };

  var dados = null;
  var estadoAtual = null;
  var vistaAnterior = null;

  // Telas: execução (principal), obras e ranking. Elementos [data-vista] só aparecem na tela correspondente;
  // os links do menu carregam os filtros atuais (só a tela muda).
  function aplicarVista() {
    var v = estadoAtual.v || 'execucao';
    Array.prototype.forEach.call(document.querySelectorAll('[data-vista]'), function (e) { e.hidden = e.getAttribute('data-vista') !== v; });
    document.body.dataset.tela = v; // não usar data-vista aqui: [data-vista] são as seções que alternam
    Array.prototype.forEach.call(document.querySelectorAll('.menu-item'), function (a) {
      var alvo = a.getAttribute('data-vista-link');
      var h = P.estado.escrever(Object.assign({}, estadoAtual, { v: alvo === 'execucao' ? null : alvo, det: null }));
      a.setAttribute('href', h || '#');
      if (alvo === v) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
    if (P.menu && P.menu.atualizarIlha) P.menu.atualizarIlha(); // a ilha do menu desliza até o item atual
    if (vistaAnterior !== null && vistaAnterior !== v && window.scrollTo) window.scrollTo(0, 0);
    vistaAnterior = v;
  }

  function principal() { return document.getElementById('conteudo'); }
  function esc(t) { return P.formato.esc(t); }

  // Aviso no topo do main (carregando, erro, vazio); some quando o estado é ok.
  function aviso(html, classe) {
    var main = principal();
    var el = document.getElementById('aviso-estado');
    if (!html) { if (el && el.parentNode) el.parentNode.removeChild(el); return; }
    if (!el) {
      el = document.createElement('div');
      el.id = 'aviso-estado';
      el.setAttribute('role', 'status');
      main.insertBefore(el, main.firstChild);
    }
    el.className = classe;
    el.innerHTML = html;
  }

  function mudarHash(estado) {
    var h = P.estado.escrever(estado);
    if (h === '' && !location.hash) { aoMudar(); return; }
    location.hash = h;
  }

  // D20: com um fiscal escolhido, a lista de equipes é só a dele; trocar o fiscal tira a equipe que não for dele.
  function ajustarEquipe(novo, parcial) {
    if (!('fis' in parcial) || !dados || novo.fis === null || novo.fis === undefined || !novo.eq) return;
    if (P.metricas.equipesDoFiscal(dados, String(novo.fis)).indexOf(novo.eq) < 0) novo.eq = null;
  }

  var acoes = {
    alternarFiltro: function (chave, valor) { var novo = P.estado.alternar(estadoAtual, chave, valor); ajustarEquipe(novo, chave === 'fis' ? { fis: 1 } : {}); mudarHash(novo); },
    definirFiltros: function (parcial) {
      var novo = Object.assign({}, estadoAtual, parcial);
      ajustarEquipe(novo, parcial);
      if (!('det' in parcial)) novo.det = null;
      mudarHash(novo);
    },
    limpar: function () { var n = P.estado.limpar(estadoAtual); n.det = null; mudarHash(n); },
    abrirDetalhe: function (id) { mudarHash(Object.assign({}, estadoAtual, { det: id })); },
    fecharDetalhe: function () { mudarHash(Object.assign({}, estadoAtual, { det: null })); }
  };

  function pronto() { document.body.dataset.pronto = '1'; }

  function chamarSecao(nome, resultado, ctx) {
    var s = P.secoes[nome];
    var el = document.getElementById(ELEMENTOS[nome]);
    if (!s || typeof s.render !== 'function' || !el) return;
    try {
      s.render(el, resultado, ctx);
    } catch (e) {
      if (window.console) console.error('Falha na seção ' + nome, e);
      el.innerHTML = '<div class="estado-erro">Não foi possível exibir esta seção.</div>';
    }
  }

  // --- Foco: depois de re-renderizar, devolve o foco ao controle equivalente (mesmo data-acao/valor, filtro ou linha).
  function secaoDe(el) {
    var sec = el && el.closest ? el.closest('[id^="sec-"]') : null;
    return sec && sec.id !== 'sec-detalhe' && document.getElementById('conteudo').contains(sec) ? sec : null;
  }
  function aspas(v) { return String(v).replace(/\\/g, '\\\\').replace(/"/g, '\\"'); }
  function lembrarFoco() {
    var a = document.activeElement;
    var sec = secaoDe(a);
    if (!sec) return null;
    var sel = null, c, tr;
    if ((c = a.closest('[data-acao]')) && c.hasAttribute('data-acao-valor')) {
      sel = '[data-acao="' + aspas(c.getAttribute('data-acao')) + '"][data-acao-valor="' + aspas(c.getAttribute('data-acao-valor')) + '"]';
    } else {
      ['data-filtro', 'data-periodo', 'data-remover', 'data-data'].some(function (k) {
        if (a.hasAttribute(k)) { sel = '[' + k + '="' + aspas(a.getAttribute(k)) + '"]'; return true; }
        return false;
      });
      if (!sel && a.hasAttribute('data-limpar')) sel = '[data-limpar]';
      if (!sel && a.classList.contains('tabela-ordenar')) sel = '.tabela-ordenar[data-chave="' + aspas(a.getAttribute('data-chave')) + '"]';
      if (!sel && (tr = a.closest('tbody tr[data-id]'))) {
        sel = 'tbody tr[data-id="' + aspas(tr.getAttribute('data-id')) + '"]';
        if (a !== tr) {
          if (!a.classList.contains('tabela-celula-link')) return null;
          sel += ' .tabela-celula-link[data-chave="' + aspas(a.getAttribute('data-chave')) + '"]';
        }
      }
    }
    return sel ? { sec: sec.id, sel: sel } : null;
  }
  function restaurarFoco(m) {
    if (!m) return;
    var a = document.activeElement;
    if (a && a !== document.body && document.contains(a)) return; // alguém (detalhe, seção) já cuidou do foco
    var sec = document.getElementById(m.sec);
    var novo = sec && sec.querySelector(m.sel);
    if (novo && novo.focus) novo.focus({ preventScroll: true });
  }

  function renderizar() {
    var main = principal();
    var lido = P.estado.ler(location.hash);
    var v = P.estado.valido(lido, dados);
    estadoAtual = v.estado;
    var foco = lembrarFoco();
    // Intervalo invertido (ini > fim) foi normalizado em valido(): a URL passa a refletir o período mostrado.
    if (v.normalizado) {
      var hn = P.estado.escrever(estadoAtual);
      if (history.replaceState) history.replaceState(null, '', location.pathname + location.search + (hn || '#'));
    }
    aplicarVista();
    var resultado = P.metricas.calcular(dados, estadoAtual);
    var ctx = { dados: dados, estado: estadoAtual, resultado: resultado, formato: P.formato, acoes: acoes, descartados: v.descartados };

    var vazio = resultado.indicadores.programadas === 0 && resultado.fora_programacao.length === 0;
    main.dataset.estado = vazio ? 'vazio' : 'ok';
    if (vazio) {
      aviso('<span>Sem dados no filtro</span> <button type="button" class="btn-filtro" data-acao="limpar">Limpar filtros</button>', 'estado-vazio');
      var b = document.querySelector('#aviso-estado [data-acao="limpar"]');
      if (b) b.onclick = function () { acoes.limpar(); };
    } else {
      aviso('');
    }

    ORDEM.forEach(function (n) { chamarSecao(n, resultado, ctx); });
    restaurarFoco(foco);

    var d = P.secoes.detalhe;
    if (d) {
      if (estadoAtual.det && typeof d.abrir === 'function') d.abrir(estadoAtual.det, ctx);
      else if (!estadoAtual.det && typeof d.fechar === 'function') d.fechar();
    }
    pronto();
  }

  function aoMudar() {
    if (!dados) return;
    try { renderizar(); } catch (e) { mostrarErro(e); }
  }

  function mostrarErro(e) {
    principal().dataset.estado = 'erro';
    aviso('<p>Não foi possível carregar os dados: ' + esc((e && e.message) || e) + '</p><button type="button" class="btn-filtro" id="btn-retentar">Tentar de novo</button>', 'estado-erro');
    document.getElementById('btn-retentar').onclick = iniciar;
    pronto();
  }

  function iniciar() {
    delete document.body.dataset.pronto;
    dados = null;
    principal().dataset.estado = 'carregando';
    aviso('Carregando dados…', 'estado-carregando');
    var p;
    try { p = P.dados.carregar(); } catch (e) { p = Promise.reject(e); }
    p.then(function (d) {
      dados = d;
      renderizar();
    }).catch(mostrarErro);
  }

  window.addEventListener('hashchange', aoMudar);
  iniciar();
})();
