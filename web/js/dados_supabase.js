// Leitura do Supabase (PostgREST) no formato do contrato de dados. Só a chave pública; sem escrita.
// PAINEL.dadosSupabase.carregar(config, fetchFn) → Promise<dados>. config = {supabaseUrl, chavePublica}.
(function () {
  var PAINEL = (window.PAINEL = window.PAINEL || {});
  var PAGINA = 1000; // o PostgREST devolve no máximo 1000 linhas por chamada

  function cabecalhos(chave, json) {
    var h = { apikey: chave };
    if (/^eyJ/.test(chave)) h.Authorization = 'Bearer ' + chave; // chave legada (JWT); a sb_publishable_ não vai em Authorization
    if (json) h['Content-Type'] = 'application/json';
    return h;
  }

  function criarLeitor(config, fetchFn) {
    var base = String(config.supabaseUrl).replace(/\/+$/, '') + '/rest/v1/';
    var chave = String(config.chavePublica);

    function chamar(recurso, caminho, opcoes) {
      return fetchFn(base + caminho, opcoes).then(
        function (r) {
          if (!r.ok) throw new Error('Falha ao ler ' + recurso + ' (HTTP ' + r.status + ')');
          return r.json();
        },
        function () { throw new Error('Falha ao ler ' + recurso + ' (sem conexão)'); }
      );
    }

    // Pagina de 1000 em 1000 até vir uma página incompleta. ordem é obrigatória (paginação estável).
    function paginado(recurso, caminho, ordem, corpo) {
      var linhas = [];
      function pagina(offset) {
        var sep = caminho.indexOf('?') < 0 ? '?' : '&';
        var url = caminho + sep + 'order=' + ordem + '&limit=' + PAGINA + '&offset=' + offset;
        var op = corpo
          ? { method: 'POST', headers: cabecalhos(chave, true), body: JSON.stringify(corpo) }
          : { method: 'GET', headers: cabecalhos(chave, false) };
        return chamar(recurso, url, op).then(function (lote) {
          linhas = linhas.concat(lote);
          return lote.length < PAGINA ? linhas : pagina(offset + PAGINA);
        });
      }
      return pagina(0);
    }

    function um(recurso, caminho) {
      return chamar(recurso, caminho, { method: 'GET', headers: cabecalhos(chave, false) });
    }
    return { paginado: paginado, um: um };
  }

  function carregar(config, fetchFn) {
    if (!config || !config.supabaseUrl || !config.chavePublica) {
      return Promise.reject(new Error('Configuração do Supabase ausente'));
    }
    var f = fetchFn || (typeof window.fetch === 'function' ? window.fetch.bind(window) : null);
    if (!f) return Promise.reject(new Error('fetch indisponível'));
    var L = criarLeitor(config, f);

    return L.um('v_painel_meta', 'v_painel_meta').then(function (linhas) {
      var m = linhas && linhas[0];
      if (!m) throw new Error('Falha ao ler v_painel_meta (sem linha)');
      return Promise.all([
        L.paginado('fiscais', 'fiscais', 'id'),
        L.paginado('equipe_fiscal', 'equipe_fiscal', 'id'),
        L.paginado('motivos', 'motivos?ativo=eq.true', 'id'),
        L.paginado('v_painel_equipes', 'v_painel_equipes', 'prefixo'),
        L.paginado('fn_execucao_programacao', 'rpc/fn_execucao_programacao', 'id', { ref: m.agora }),
      ]).then(function (r) {
        var erros = m.ultima_sincronizacao_erros || [];
        var sinc = null;
        if (m.ultima_sincronizacao) {
          sinc = Object.assign({}, m.ultima_sincronizacao, {
            erros_lista: erros.filter(function (e) { return e.gravidade === 'erro'; }),
            avisos_lista: erros.filter(function (e) { return e.gravidade !== 'erro'; }),
          });
        }
        return {
          versao: 1,
          meta: {
            fonte: 'supabase',
            aviso: null,
            referencia: m.agora,
            ultima_atualizacao: m.ultima_atualizacao,
            sincronizacao: sinc,
          },
          fiscais: r[0].map(function (x) { return { id: String(x.id), nome: x.nome }; }),
          equipes: r[3].map(function (x) { return { prefixo: x.prefixo, polo: x.polo, ativa: x.ativa }; }),
          vigencias: r[1].map(function (x) {
            return { equipe: x.equipe, fiscal: String(x.fiscal_id), inicio: x.inicio, fim: x.fim };
          }),
          motivos: r[2].map(function (x) { return { id: x.id, nome: x.nome, exige_observacao: x.exige_observacao }; }),
          programacao: r[4].filter(function (x) { return !x.removida_em; }).map(function (x) {
            return {
              id: String(x.id), data: x.data, equipe: x.equipe, obra: x.obra,
              fiscal: x.fiscal_id == null ? null : String(x.fiscal_id),
              status: x.status, motivo_id: x.motivo_id, observacao: x.observacao, origem: x.origem,
              tem_programacao_posterior: x.tem_programacao_posterior,
              prog: x.colunas, reports: [], correcao: null,
            };
          }),
          fora_programacao: [],
        };
      });
    });
  }

  PAINEL.dadosSupabase = { carregar: carregar };
})();
