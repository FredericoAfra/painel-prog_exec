// Lista "Obras não executadas e sem retorno" (R3, R7): usa PAINEL.tabela; clique/Enter na linha abre o detalhe.
(function () {
  var P = (window.PAINEL = window.PAINEL || {});
  P.secoes = P.secoes || {};

  var CODIGOS = { 'Executada': 'executada', 'Parcial': 'parcial', 'Não executada': 'nao-executada', 'Sem retorno': 'sem-retorno', 'Aguardando': 'aguardando' };
  var MARCAS = { 'Executada': '✔', 'Parcial': '◐', 'Não executada': '✖', 'Sem retorno': '○', 'Aguardando': '…' };
  var lembrado = null; // id da linha que abriu o detalhe, para devolver o foco ao fechar

  function trecho(texto) {
    var t = String(texto == null ? '' : texto).replace(/\s+/g, ' ').trim();
    return t.length > 80 ? t.slice(0, 80) + '…' : t;
  }

  function ultimoReport(l) {
    var r = (l.reports || []).slice().sort(function (a, b) { return a.em < b.em ? -1 : a.em > b.em ? 1 : 0; });
    return r.length ? r[r.length - 1] : null;
  }

  // Liga a tabela (reconstruída a cada ordenação/busca) ao teclado e ao foco; tabindex/data-ref vêm da marcação (def.linhaFocavel).
  function ligar(el, ref, abrir) {
    el.addEventListener('click', function (ev) {
      var tr = ev.target.closest && ev.target.closest('tbody tr[data-id]');
      if (tr) lembrado = ref + ':' + tr.getAttribute('data-id');
    }, true);
    el.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Enter' || ev.target.tagName !== 'TR') return;
      var id = ev.target.getAttribute('data-id');
      if (!id) return;
      ev.preventDefault();
      lembrado = ref + ':' + id;
      abrir(id);
    });
  }

  function devolverFoco(el, ref, estado) {
    if (estado.det || !lembrado || lembrado.indexOf(ref + ':') !== 0) return;
    var id = lembrado.slice(ref.length + 1);
    lembrado = null;
    var tr = el.querySelector('tbody tr[data-id="' + id.replace(/"/g, '\\"') + '"]');
    if (tr) tr.focus();
  }

  P.secoes._lista = { CODIGOS: CODIGOS, MARCAS: MARCAS, trecho: trecho, ultimoReport: ultimoReport, ligar: ligar, devolverFoco: devolverFoco };

  function render(el, resultado, ctx) {
    var L = P.secoes._lista;
    var fiscais = {}, motivos = {};
    (ctx.dados.fiscais || []).forEach(function (f) { fiscais[f.id] = f.nome; });
    (ctx.dados.motivos || []).forEach(function (m) { motivos[m.id] = m.nome; });
    var linhas = resultado.pendentes.map(function (l) {
      var r = L.ultimoReport(l);
      return {
        id: l.id, data: l.data, equipe: l.equipe, fiscal: l.fiscal ? (fiscais[l.fiscal] || l.fiscal) : 'Sem fiscal',
        obra: l.obra, status: l.status, motivo: l.motivo_id != null ? (motivos[l.motivo_id] || '') : '',
        observacao: l.observacao || '', trecho: r ? L.trecho(r.texto) : ''
      };
    });
    el.innerHTML = '<h2>Obras não executadas e sem retorno</h2><div class="tabela-corpo"></div>';
    var corpo = el.querySelector('.tabela-corpo');
    if (!linhas.length) {
      corpo.innerHTML = '<p class="lista-vazia">Nenhuma obra não executada ou sem retorno no filtro</p>';
      return;
    }
    P.tabela.render(corpo, {
      id: 'pendentes',
      colunas: [
        { chave: 'data', rotulo: 'Data', tipo: 'data' },
        { chave: 'equipe', rotulo: 'Equipe', tipo: 'texto' },
        { chave: 'fiscal', rotulo: 'Fiscal', tipo: 'texto' },
        { chave: 'obra', rotulo: 'Obra', tipo: 'texto' },
        { chave: 'status', rotulo: 'Status', tipo: 'texto',
          classe: function (l) { return 'selo-st st-' + L.CODIGOS[l.status]; },
          prefixo: function (l) { return L.MARCAS[l.status]; } },
        { chave: 'motivo', rotulo: 'Motivo', tipo: 'texto' },
        { chave: 'observacao', rotulo: 'Observação', tipo: 'texto' },
        { chave: 'trecho', rotulo: 'Trecho do report', tipo: 'texto', classe: function () { return 'trecho'; } }
      ],
      linhas: linhas,
      ordem: { chave: 'data', dir: 'desc' },
      busca: { rotulo: 'Buscar obra', campo: 'obra' },
      idLinha: function (l) { return l.id; },
      aoClicarLinha: function (l) { ctx.acoes.abrirDetalhe(l.id); },
      linhaFocavel: 'pend',
      exportar: { nome: 'pendentes', titulo: 'Obras não executadas e sem retorno' },
      ctx: ctx
    });
    L.ligar(corpo, 'pend', ctx.acoes.abrirDetalhe);
    L.devolverFoco(el, 'pend', ctx.estado);
  }

  P.secoes.pendentes = { render: render };
})();
