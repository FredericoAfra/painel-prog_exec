// Camada de dados única: PAINEL.dados.carregar(opcoes) → Promise<dados no formato do contrato (PLANO.md › Contrato de dados F1)>.
// F1: lê window.DADOS_FICTICIOS (web/ficticio/dados_ficticios.js). Sem rede: nenhuma URL externa.
// Simulação de estados: opcoes.simular tem prioridade sobre ?simular=carregando|erro|vazio na URL.
// F2: trocar só este arquivo pela leitura de v_execucao_programacao no Supabase.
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

  function carregar(opcoes) {
    var simular = opcoes && opcoes.simular != null ? opcoes.simular : simulacaoDaUrl();

    if (simular === 'carregando') {
      return new Promise(function () {});
    }
    if (simular === 'erro') {
      return Promise.reject(new Error('Falha simulada ao carregar os dados'));
    }

    var d = window.DADOS_FICTICIOS;
    if (!d) {
      return Promise.reject(new Error('Dados não encontrados'));
    }
    var falta = validar(d);
    if (falta.length) {
      return Promise.reject(new Error('Dados fora do contrato; faltando: ' + falta.join(', ')));
    }

    if (simular === 'vazio') {
      d = Object.assign({}, d, { programacao: [], fora_programacao: [] });
    }
    return Promise.resolve(d);
  }

  PAINEL.dados = { carregar: carregar, fonte: 'ficticio' };
})();
