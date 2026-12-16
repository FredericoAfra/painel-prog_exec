// Camada de dados única: PAINEL.dados.carregar(opcoes) → Promise<dados no formato do contrato (PLANO.md › Contrato de dados F1)>.
// Fonte: opcoes.fonte > ?fonte=ficticio|supabase > supabase em http(s), fictício em file://.
// Simulação de estados: opcoes.simular tem prioridade sobre ?simular=carregando|erro|vazio na URL.
// Simulações: ?simular=carregando|erro|vazio|alerta|atrasada.
(function () {
  var PAINEL = (window.PAINEL = window.PAINEL || {});
  PAINEL.secoes = PAINEL.secoes || {};

  var LISTAS = ['fiscais', 'equipes', 'vigencias', 'motivos', 'programacao', 'fora_programacao'];

  function simulacaoDaUrl() {
    var busca = (window.location && window.location.search) || '';
    var m = /[?&]simular=([^&#]*)/.exec(busca);
    return m ? decodeURIComponent(m[1]) : null;
  }

  function validar(d) {
    var falta = [];
    if (!d || typeof d !== 'object') return ['objeto inteiro'];
    if (d.versao !== 1) falta.push('versao (esperado 1)');
    if (!d.meta || !d.meta.referencia) falta.push('meta.referencia');
    LISTAS.forEach(function (k) {
      if (!Array.isArray(d[k])) falta.push(k);
    });
    return falta;
  }

  function fonteEscolhida(opcoes) {
    if (opcoes && opcoes.fonte) return opcoes.fonte;
    var busca = (window.location && window.location.search) || '';
    var m = /[?&]fonte=([^&#]*)/.exec(busca);
    if (m && (m[1] === 'ficticio' || m[1] === 'supabase')) return m[1];
    var proto = window.location && window.location.protocol;
    return proto === 'http:' || proto === 'https:' ? 'supabase' : 'ficticio';
  }

  // Injeta um script e espera o onload; sem document (testes em Node) rejeita.
  function injetar(src, mensagem) {
    return new Promise(function (resolve, reject) {
      if (typeof document === 'undefined') return reject(new Error(mensagem));
      var s = document.createElement('script');
      s.src = src;
      s.onload = function () { resolve(); };
      s.onerror = function () { reject(new Error(mensagem)); };
      document.head.appendChild(s);
    });
  }

  function dataHoraBelem(ms) { // ms (UTC) → 'AAAA-MM-DDTHH:MM:SS-03:00'
    return new Date(ms - 3 * 3600000).toISOString().slice(0, 19) + '-03:00';
  }

  function aplicarAlerta(d, simular) {
    var meta = Object.assign({}, d.meta);
    if (simular === 'alerta') {
      meta.sincronizacao = {
        status: 'ok_com_erros', fim: meta.ultima_atualizacao, erros: 3, avisos: 1,
        erros_lista: [
          { gravidade: 'erro', codigo: 'EQUIPE_DESCONHECIDA', linha: 14, mensagem: "Equipe desconhecida: 'EQ 99'" },
          { gravidade: 'erro', codigo: 'DATA_INVALIDA', linha: 20, mensagem: 'Data inválida' },
          { gravidade: 'erro', codigo: 'NOTA_INVALIDA', linha: 31, mensagem: 'Nota inválida' },
        ],
        avisos_lista: [{ gravidade: 'aviso', codigo: 'LINHA_DUPLICADA', linha: 40, mensagem: 'Linha duplicada' }],
      };
    } else {
      meta.ultima_atualizacao = dataHoraBelem(Date.parse(meta.referencia) - 7 * 3600000);
      meta.sincronizacao = { status: 'ok', fim: meta.ultima_atualizacao, erros: 0, avisos: 0, erros_lista: [], avisos_lista: [] };
    }
    return Object.assign({}, d, { meta: meta });
  }

  function lerFicticio() {
    if (window.DADOS_FICTICIOS) return Promise.resolve(window.DADOS_FICTICIOS);
    return injetar('ficticio/dados_ficticios.js', 'Dados fictícios não encontrados').then(function () {
      if (!window.DADOS_FICTICIOS) throw new Error('Dados fictícios não encontrados');
      return window.DADOS_FICTICIOS;
    });
  }

  function lerSupabase(opcoes) {
    var pronta = window.PAINEL_CONFIG ? Promise.resolve() : injetar('config.js', 'Configuração do Supabase ausente');
    return pronta.then(function () {
      var cfg = window.PAINEL_CONFIG;
      if (!cfg || !cfg.supabaseUrl || !cfg.chavePublica) throw new Error('Configuração do Supabase ausente');
      return PAINEL.dadosSupabase.carregar(cfg, opcoes && opcoes.fetch);
    });
  }

  function carregar(opcoes) {
    var simular = opcoes && opcoes.simular != null ? opcoes.simular : simulacaoDaUrl();

    if (simular === 'carregando') {
      return new Promise(function () {});
    }
    if (simular === 'erro') {
      return Promise.reject(new Error('Falha simulada ao carregar os dados'));
    }

    var simulaFicticio = simular === 'alerta' || simular === 'atrasada';
    var fonte = simulaFicticio ? 'ficticio' : fonteEscolhida(opcoes);
    PAINEL.dados.fonte = fonte;

    return (fonte === 'supabase' ? lerSupabase(opcoes) : lerFicticio()).then(function (d) {
      var falta = validar(d);
      if (falta.length) {
        throw new Error('Dados fora do contrato; faltando: ' + falta.join(', '));
      }
      if (simular === 'vazio') {
        d = Object.assign({}, d, { programacao: [], fora_programacao: [] });
      }
      if (simulaFicticio) d = aplicarAlerta(d, simular);
      return d;
    });
  }

  PAINEL.dados = { carregar: carregar, fonte: 'ficticio' };
})();
