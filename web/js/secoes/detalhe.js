// Detalhe da obra (modal): linha da programação + report original + correção. Abre/fecha pelo hash det=<id> (via ctx.acoes).
(function () {
  var P = (window.PAINEL = window.PAINEL || {});
  P.secoes = P.secoes || {};

  var COLUNAS = ['DATA', 'SEMANA', 'NOTA', 'STATUS', 'POSTE', 'INTERVENÇAO', 'PEP', 'DESCRIÇÃO', 'LOCALIDADE', 'EQUIPE', 'CLIENTES ATENDIDOS', 'OBSERVAÇÃO'];
  var CODIGOS = { 'Executada': 'executada', 'Parcial': 'parcial', 'Não executada': 'nao-executada', 'Aguardando': 'aguardando' };

  var ctxAtual = null;
  var idAberto = null;
  var anterior = null; // elemento que tinha o foco antes de abrir

  function esc(t) { return P.formato.esc(t); }
  function vazio(v) { return v == null || v === '' ? '—' : String(v); }

  function achar(dados, id) {
    var i, l = dados.programacao || [];
    for (i = 0; i < l.length; i++) if (l[i].id === id) return { item: l[i], fora: false };
    l = dados.fora_programacao || [];
    for (i = 0; i < l.length; i++) if (l[i].id === id) return { item: l[i], fora: true };
    return null;
  }

  function motivoNome(dados, id) {
    if (id == null) return null;
    var m = (dados.motivos || []).filter(function (x) { return x.id === id; })[0];
    return m ? m.nome : null;
  }

  function fiscalNome(dados, id) {
    if (!id) return null;
    var f = (dados.fiscais || []).filter(function (x) { return x.id === id; })[0];
    return f ? f.nome : id;
  }

  function selo(status) {
    var c = CODIGOS[status] || 'aguardando';
    return '<span class="det-selo" style="--cor:var(--st-' + c + ')"><i aria-hidden="true"></i>' + esc(status) + '</span>';
  }

  function par(rotulo, valorHtml) {
    return '<dt>' + esc(rotulo) + '</dt><dd>' + valorHtml + '</dd>';
  }

  function blocoReport(r, vale) {
    var meta = esc(P.formato.dataHora(r.em)) + ' · ' + esc(vazio(r.autor));
    return '<article class="det-report' + (vale ? ' vale' : '') + '">' +
      '<header><span>' + meta + '</span>' + (vale ? '<strong class="det-vale">vale este (R4)</strong>' : '') + '</header>' +
      '<pre>' + esc(r.texto) + '</pre></article>';
  }

  function conteudo(dados, achado) {
    var it = achado.item;
    var h = '';
    var fisc = fiscalNome(dados, it.fiscal);
    var mot = motivoNome(dados, it.motivo_id) || (it.status === 'Não executada' ? 'Sem justificativa' : null);
    var origem = achado.fora ? 'report' : it.origem;

    h += '<h2 id="det-titulo">Obra ' + esc(it.obra) + ' — ' + esc(it.equipe) + ' — ' + esc(P.formato.data(it.data)) + '</h2>';

    h += '<dl class="det-resumo">';
    h += par('Status final', selo(it.status));
    h += par('Origem', esc(vazio(origem)));
    h += par('Fiscal', fisc ? esc(fisc) : '<span class="det-alerta" role="note">Sem fiscal</span>');
    h += par('Motivo', esc(vazio(mot)));
    h += par('Observação', esc(vazio(it.observacao)));
    h += '</dl>';

    h += '<section class="det-secao"><h3>Linha da programação</h3>';
    if (achado.fora) {
      h += '<p class="det-aviso">Obra fora da programação desta equipe nesta data (R9)</p>';
    } else {
      h += '<dl class="det-prog">';
      COLUNAS.forEach(function (c) {
        var rot = c === 'STATUS' ? 'STATUS (na programação)' : c;
        h += par(rot, esc(vazio((it.prog || {})[c])));
      });
      h += '</dl>';
    }
    h += '</section>';

    h += '<section class="det-secao"><h3>Report original</h3>';
    var reports = achado.fora ? (it.report ? [it.report] : []) : (it.reports || []);
    if (!reports.length) {
      h += '<p class="det-vazio">Sem report</p>';
    } else {
      var ord = reports.slice().sort(function (a, b) { return a.em < b.em ? 1 : a.em > b.em ? -1 : 0; });
      ord.forEach(function (r, i) { h += blocoReport(r, i === 0); });
    }
    h += '</section>';

    if (!achado.fora && it.correcao) {
      var c = it.correcao;
      var cm = motivoNome(dados, c.motivo_id);
      h += '<section class="det-secao"><h3>Correção</h3><dl class="det-prog">';
      h += par('Por', esc(vazio(c.por)));
      h += par('Em', esc(P.formato.dataHora(c.em)));
      h += par('Status corrigido', selo(c.status));
      h += par('Motivo corrigido', esc(vazio(cm)));
      h += par('Observação corrigida', esc(vazio(c.observacao)));
      h += par('Justificativa', esc(vazio(c.justificativa)));
      h += '</dl></section>';
    }
    return h;
  }

  function focaveis(raiz) {
    return Array.prototype.slice.call(raiz.querySelectorAll('button,[href],input,select,textarea,[tabindex]:not([tabindex="-1"])'));
  }

  function aoTecla(e) {
    var host = document.getElementById('detalhe');
    if (!host || !idAberto) return;
    if (e.key === 'Escape') {
      e.preventDefault();
      if (ctxAtual) ctxAtual.acoes.fecharDetalhe();
    } else if (e.key === 'Tab') {
      var f = focaveis(host);
      if (!f.length) return;
      var a = document.activeElement;
      if (e.shiftKey && (a === f[0] || !host.contains(a))) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && (a === f[f.length - 1] || !host.contains(a))) { e.preventDefault(); f[0].focus(); }
    }
  }

  function abrir(id, ctx) {
    var host = document.getElementById('detalhe');
    if (!host) return;
    ctxAtual = ctx;
    var achado = achar(ctx.dados, id);
    if (!achado) { // id inexistente: não abre e tira det do hash
      if (idAberto) fechar();
      ctx.acoes.fecharDetalhe();
      return;
    }
    if (idAberto === id && host.firstChild) return; // já aberto: não perde foco nem rolagem
    if (!idAberto) anterior = document.activeElement;
    idAberto = id;

    host.innerHTML = '<div class="det-fundo" data-det="fundo"><div class="det-painel" role="dialog" aria-modal="true" aria-labelledby="det-titulo" tabindex="-1">' +
      '<button type="button" class="det-fechar" aria-label="Fechar" data-det="fechar">Fechar (x)</button>' +
      '<div class="det-corpo">' + conteudo(ctx.dados, achado) + '</div></div></div>';
    host.className = 'aberto';
    document.body.classList.add('det-aberto');

    host.querySelector('[data-det="fechar"]').onclick = function () { ctxAtual.acoes.fecharDetalhe(); };
    host.querySelector('[data-det="fundo"]').onclick = function (e) {
      if (e.target === e.currentTarget) ctxAtual.acoes.fecharDetalhe();
    };
    document.removeEventListener('keydown', aoTecla, true);
    document.addEventListener('keydown', aoTecla, true);
    host.querySelector('.det-fechar').focus();
  }

  function fechar() {
    var host = document.getElementById('detalhe');
    document.removeEventListener('keydown', aoTecla, true);
    document.body.classList.remove('det-aberto');
    if (host) { host.innerHTML = ''; host.className = ''; }
    var voltar = anterior;
    var estava = idAberto;
    idAberto = null;
    anterior = null;
    if (estava && voltar && voltar !== document.body && document.contains(voltar) && voltar.focus) voltar.focus();
  }

  P.secoes.detalhe = { abrir: abrir, fechar: fechar };
})();
