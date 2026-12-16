// Faixa de alerta da sincronização (D24) e selo "dados fictícios" (D19/D25). Aparece nas 3 telas.
(function () {
  var P = (window.PAINEL = window.PAINEL || {}); P.secoes = P.secoes || {};
  var LIMITE_MS = 6 * 3600000; // atrasada: referência − última atualização > 6 h
  var FALHAS = { erro: 1, incompleta: 1, remocao_bloqueada: 1 };

  function atrasada(meta) {
    var r = Date.parse(meta.referencia), u = Date.parse(meta.ultima_atualizacao);
    return !isNaN(r) && !isNaN(u) && r - u > LIMITE_MS;
  }
  function plural(n, s, p) { return n + ' ' + (n === 1 ? s : p); }

  function tabelaErros(lista, f) {
    var linhas = lista.map(function (e) {
      return '<tr><td>' + f.esc(e.linha == null ? '—' : e.linha) + '</td><td>' + f.esc(e.codigo) + '</td><td>' + f.esc(e.mensagem) + '</td></tr>';
    }).join('');
    return '<details class="sinc-detalhes"><summary>Ver erros</summary><div class="sinc-rolagem"><table class="sinc-tabela">' +
      '<thead><tr><th>Linha</th><th>Código</th><th>Mensagem</th></tr></thead><tbody>' + linhas + '</tbody></table></div></details>';
  }

  P.secoes.sincronizacao = {
    atrasada: atrasada,
    render: function (el, resultado, ctx) {
      var f = ctx.formato, meta = ctx.dados.meta || {}, s = meta.sincronizacao;
      var proto = document.querySelector('.prototipo');
      if (proto) proto.hidden = meta.fonte !== 'ficticio';

      var atras = atrasada(meta);
      var msgs = [], refs = [], detalhe = '';
      if (s) {
        var nErr = s.erros != null ? s.erros : (s.erros_lista || []).length;
        var nAv = s.avisos != null ? s.avisos : (s.avisos_lista || []).length;
        if (FALHAS[s.status]) {
          msgs.push('A sincronização de ' + f.dataHora(s.fim || meta.ultima_atualizacao) + ' falhou: ' + (s.mensagem || s.status) + '.');
        } else if (s.status === 'ok_com_erros') {
          msgs.push('A última sincronização (' + f.dataHora(s.fim || meta.ultima_atualizacao) + ') registrou ' + plural(nErr, 'erro', 'erros') +
            (nAv ? ' e ' + plural(nAv, 'aviso', 'avisos') : ''));
          if ((s.erros_lista || []).length) detalhe = tabelaErros(s.erros_lista, f);
        }
        refs.push('<span data-ref="sinc.status" data-valor="' + f.esc(s.status) + '"></span>');
        refs.push('<span data-ref="sinc.erros" data-valor="' + f.esc(nErr) + '"></span>');
      }
      if (atras) msgs.push('Programação sem atualização desde ' + f.dataHora(meta.ultima_atualizacao) + '.');
      if (s) refs.push('<span data-ref="sinc.atrasada" data-valor="' + (atras ? 1 : 0) + '"></span>');

      if (!msgs.length) { el.hidden = true; el.innerHTML = ''; return; }
      el.hidden = false;
      el.className = 'faixa-sinc';
      el.innerHTML = msgs.map(function (m) { return '<p class="sinc-msg">' + f.esc(m) + '</p>'; }).join('') + detalhe + refs.join('');
    }
  };
})();
