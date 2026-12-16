// Métricas do painel (R1–R9, R11, D9, D17, D20). Função pura: recebe os dados por parâmetro, sem DOM.
(function () {
  var P = (window.PAINEL = window.PAINEL || {});
  P.secoes = P.secoes || {};

  var ROTULOS = {
    executada: 'Executada',
    parcial: 'Parcial',
    nao_executada: 'Não executada',
    aguardando: 'Aguardando'
  };
  var CODIGOS = {};
  Object.keys(ROTULOS).forEach(function (c) { CODIGOS[ROTULOS[c]] = c; });
  var COD_LISTA = ['executada', 'parcial', 'nao_executada', 'aguardando'];
  var SEM_JUSTIFICATIVA = 'sj'; // D20: id da categoria "Sem justificativa" (Não executada sem motivo) e valor do filtro de motivo

  // ---- Regras provisórias isoladas (fáceis de mudar) ----
  // R5/D9: Parcial é aderente só se a obra tem programação posterior.
  function parcialAderente(linha) {
    return linha.status === ROTULOS.parcial && !!linha.tem_programacao_posterior;
  }
  // D20: Aguardando sai do denominador da Aderência (programadas que ainda não venceram o corte).
  function denominadorAderencia(c) {
    return c.programadas - c.aguardando;
  }
  // R5 + D20: (Executadas + Parciais aderentes) / (Programadas - Aguardando) * 100; null se denominador = 0.
  function calcAderencia(executadas, parciaisAderentes, den) {
    return den > 0 ? ((executadas + parciaisAderentes) / den) * 100 : null;
  }
  // R6/D17/D20: (Programadas - Não executadas sem justificativa) / Programadas * 100; Aguardando conta como coberto.
  function calcCobertura(programadas, semJustificativa) {
    return programadas > 0 ? ((programadas - semJustificativa) / programadas) * 100 : null;
  }

  function fiscalChave(f) { return f == null ? 'sem' : f; }

  function passaFiltros(l, f) {
    if (f.fis && fiscalChave(l.fiscal) !== f.fis) return false;
    if (f.eq && l.equipe !== f.eq) return false;
    if (f.st && l.status !== ROTULOS[f.st]) return false;
    if (f.mot) {
      if (String(f.mot) === SEM_JUSTIFICATIVA) { if (!(l.status === ROTULOS.nao_executada && l.motivo_id == null)) return false; }
      else if (String(l.motivo_id) !== String(f.mot)) return false;
    }
    return true;
  }

  function contagem(linhas) {
    var c = { programadas: linhas.length, executadas: 0, parciais: 0, nao_executadas: 0, sem_justificativa: 0, aguardando: 0, parciais_aderentes: 0 };
    linhas.forEach(function (l) {
      var k = CODIGOS[l.status];
      if (k === 'executada') c.executadas++;
      else if (k === 'parcial') { c.parciais++; if (parcialAderente(l)) c.parciais_aderentes++; }
      else if (k === 'nao_executada') { c.nao_executadas++; if (l.motivo_id == null) c.sem_justificativa++; }
      else if (k === 'aguardando') c.aguardando++;
    });
    c.aderencia = calcAderencia(c.executadas, c.parciais_aderentes, denominadorAderencia(c));
    c.cobertura = calcCobertura(c.programadas, c.sem_justificativa);
    return c;
  }

  function cmpTxt(a, b) { return a < b ? -1 : a > b ? 1 : 0; }

  // per.dias (lista de datas) define o período anterior; sem ela vale o intervalo inicio..fim.
  function selecionar(dados, per, filtros) {
    var set = null;
    if (per.dias) { set = {}; per.dias.forEach(function (d) { set[d] = 1; }); }
    return dados.programacao.filter(function (l) {
      var dentro = set ? !!set[l.data] : (l.data >= per.inicio && l.data <= per.fim);
      return dentro && passaFiltros(l, filtros);
    });
  }

  // D20: dias com programação OU apontamento (report), na base inteira (sem filtros), até a data de referência.
  function diasAtivos(dados, ref) {
    var hoje = P.periodo.hojeDe(ref), set = {};
    dados.programacao.forEach(function (l) { if (l.data <= hoje) set[l.data] = 1; });
    (dados.fora_programacao || []).forEach(function (l) { if (l.data <= hoje) set[l.data] = 1; });
    return Object.keys(set).sort();
  }

  function calcular(dados, filtros) {
    filtros = filtros || {};
    var ref = dados.meta.referencia;
    var periodo = P.periodo.resolver(filtros, ref);
    var ant = P.periodo.anterior(periodo, diasAtivos(dados, ref));
    var linhas = selecionar(dados, periodo, filtros);
    var linhasAnt = selecionar(dados, ant, filtros);
    var ind = contagem(linhas);

    // Status por dia
    var porDia = {};
    P.periodo.dias(periodo.inicio, periodo.fim).forEach(function (d) {
      var o = {}; COD_LISTA.forEach(function (c) { o[c] = 0; }); porDia[d] = o;
    });
    linhas.forEach(function (l) { porDia[l.data][CODIGOS[l.status]]++; });

    // Motivos (R7 + D20): sobre as Não executadas; sem motivo = "Sem justificativa" (id 'sj'), sempre depois dos numéricos no empate
    var contMot = {};
    linhas.forEach(function (l) {
      if (l.status !== ROTULOS.nao_executada) return;
      var k = l.motivo_id == null ? SEM_JUSTIFICATIVA : l.motivo_id;
      contMot[k] = (contMot[k] || 0) + 1;
    });
    var motivos = Object.keys(contMot).map(function (id) {
      return { motivo_id: id === SEM_JUSTIFICATIVA ? id : +id, qtd: contMot[id], pct: ind.nao_executadas > 0 ? (contMot[id] / ind.nao_executadas) * 100 : null };
    }).sort(function (a, b) {
      var as = a.motivo_id === SEM_JUSTIFICATIVA, bs = b.motivo_id === SEM_JUSTIFICATIVA;
      return b.qtd - a.qtd || (as - bs) || (as ? 0 : a.motivo_id - b.motivo_id);
    });

    // Aderência por fiscal
    var gf = {};
    linhas.forEach(function (l) { var k = fiscalChave(l.fiscal); (gf[k] = gf[k] || []).push(l); });
    var aderFiscal = Object.keys(gf).map(function (k) {
      var c = contagem(gf[k]);
      return { fiscal: k, programadas: c.programadas, executadas: c.executadas, aderentes: c.executadas + c.parciais_aderentes, aderencia: c.aderencia };
    }).sort(function (a, b) {
      var an = a.aderencia == null, bn = b.aderencia == null;
      if (an !== bn) return an ? 1 : -1;
      if (!an && a.aderencia !== b.aderencia) return b.aderencia - a.aderencia;
      return b.programadas - a.programadas || cmpTxt(a.fiscal, b.fiscal);
    });

    // Tabela por equipe × fiscal
    var ge = {};
    linhas.forEach(function (l) {
      var k = l.equipe + '|' + fiscalChave(l.fiscal);
      (ge[k] = ge[k] || { equipe: l.equipe, fiscal: fiscalChave(l.fiscal), linhas: [] }).linhas.push(l);
    });
    function colunas(c) {
      return { programadas: c.programadas, executadas: c.executadas, parciais: c.parciais, nao_executadas: c.nao_executadas, aderencia: c.aderencia };
    }
    var equipes = Object.keys(ge).map(function (k) {
      var g = ge[k], o = { equipe: g.equipe, fiscal: g.fiscal };
      var c = colunas(contagem(g.linhas));
      Object.keys(c).forEach(function (x) { o[x] = c[x]; });
      return o;
    }).sort(function (a, b) { return cmpTxt(a.equipe, b.equipe) || cmpTxt(a.fiscal, b.fiscal); });

    // Obras (D27): o filtro escolhe quais obras aparecem e vale para programadas, executadas, dias e equipes.
    // Município, dias restantes, % de conclusão e última programação olham TODAS as linhas da obra (sem filtros).
    var todasObra = {};
    dados.programacao.forEach(function (l) { (todasObra[l.obra] = todasObra[l.obra] || []).push(l); });
    var refDia = String(dados.meta.referencia).slice(0, 10);
    function visaoObra(ls) {
      var dias = {}, exec = {}, maior = '';
      ls.forEach(function (l) {
        dias[l.data] = 1;
        if (l.status === ROTULOS.executada) exec[l.data] = 1;
        if (l.data > maior) maior = l.data;
      });
      var datas = Object.keys(dias), nd = datas.length;
      var cands = ls.filter(function (l) { return l.data === maior; }).map(function (l) {
        return String((l.prog && l.prog.LOCALIDADE) || '').trim();
      }).filter(function (m) { return m !== ''; }).sort(cmpTxt);
      return {
        ultima_data: maior,
        dias_restantes: datas.filter(function (d) { return d > refDia; }).length,
        conclusao: nd > 0 ? (Object.keys(exec).length / nd) * 100 : null,
        municipio: cands.length ? cands[0] : ''
      };
    }
    var go = {};
    linhas.forEach(function (l) { (go[l.obra] = go[l.obra] || []).push(l); });
    var obras = Object.keys(go).map(function (k) {
      var ls = go[k], eq = {}, dd = {};
      ls.forEach(function (l) { eq[l.equipe] = 1; dd[l.data] = 1; });
      var c = contagem(ls), v = visaoObra(todasObra[k] || ls);
      return { obra: k, municipio: v.municipio, equipes: Object.keys(eq).sort(cmpTxt), programadas: c.programadas, executadas: c.executadas, dias: Object.keys(dd).length, dias_restantes: v.dias_restantes, conclusao: v.conclusao, ultima_data: v.ultima_data };
    }).sort(function (a, b) { return cmpTxt(b.ultima_data, a.ultima_data) || cmpTxt(a.obra, b.obra); });

    // Ranking (D26): aderência desc, depois executadas desc, depois id. Posição só é dividida com aderência E executadas iguais. Sem aderência (sem programadas Aderentes na base) fica sem posição.
    function posicionar(lista) {
      var pos = 0, ant = null, antExec = null;
      return lista.map(function (x, i) {
        if (x.aderencia == null) return Object.assign({}, x, { pos: null });
        if (ant === null || Math.abs(x.aderencia - ant) > 1e-9 || x.executadas !== antExec) pos = i + 1;
        ant = x.aderencia; antExec = x.executadas;
        return Object.assign({}, x, { pos: pos });
      });
    }
    function porAderencia(a, b) {
      var an = a.aderencia == null, bn = b.aderencia == null;
      if (an !== bn) return an ? 1 : -1;
      if (!an && Math.abs(a.aderencia - b.aderencia) > 1e-9) return b.aderencia - a.aderencia;
      return b.executadas - a.executadas || cmpTxt(a.id, b.id);
    }
    var rkFiscais = posicionar(aderFiscal.filter(function (f) { return f.fiscal !== 'sem'; }).map(function (f) {
      return { id: f.fiscal, fiscal: f.fiscal, programadas: f.programadas, executadas: f.executadas, aderencia: f.aderencia };
    }).sort(porAderencia));
    var rkEquipes = posicionar(equipes.map(function (e) {
      return { id: e.equipe + '|' + e.fiscal, equipe: e.equipe, fiscal: e.fiscal, programadas: e.programadas, executadas: e.executadas, aderencia: e.aderencia };
    }).sort(porAderencia));
    var semFiscal = aderFiscal.filter(function (f) { return f.fiscal === 'sem'; })[0] || null;

    // Pendentes (Não executadas, inclusive as sem justificativa)
    var pendentes = linhas.filter(function (l) {
      return l.status === ROTULOS.nao_executada;
    }).sort(function (a, b) {
      return cmpTxt(b.data, a.data) || cmpTxt(a.equipe, b.equipe) || cmpTxt(a.obra, b.obra) || cmpTxt(a.id, b.id);
    });

    // Fora da programação (R9)
    var fora = (dados.fora_programacao || []).filter(function (l) {
      return l.data >= periodo.inicio && l.data <= periodo.fim && passaFiltros(l, filtros);
    }).sort(function (a, b) {
      return cmpTxt(b.data, a.data) || cmpTxt(a.equipe, b.equipe) || cmpTxt(a.obra, b.obra) || cmpTxt(a.id, b.id);
    });

    return {
      periodo: periodo,
      anterior: ant,
      filtros: filtros,
      indicadores: ind,
      indicadores_anterior: contagem(linhasAnt),
      status_por_dia: porDia,
      motivos: motivos,
      aderencia_fiscal: aderFiscal,
      equipes: equipes,
      equipes_total: colunas(ind),
      pendentes: pendentes,
      obras: obras,
      ranking: { fiscais: rkFiscais, equipes: rkEquipes, sem_fiscal: semFiscal },
      fora_programacao: fora
    };
  }

  // Equipes que tiveram programação sob o fiscal (R8: pela vigência na data da obra; 'sem' = sem fiscal vigente).
  // Base inteira, não só o período: a lista do filtro não muda quando se troca o período.
  function equipesDoFiscal(dados, fis) {
    var set = {};
    dados.programacao.forEach(function (l) { if (fiscalChave(l.fiscal) === fis) set[l.equipe] = 1; });
    return Object.keys(set).sort(cmpTxt);
  }

  // fis (opcional): restringe a lista de equipes às do fiscal escolhido.
  function opcoes(dados, fis) {
    var fiscais = dados.fiscais.map(function (f) { return { id: f.id, nome: f.nome }; });
    fiscais.push({ id: 'sem', nome: 'Sem fiscal' });
    var equipes = fis ? equipesDoFiscal(dados, fis) : dados.equipes.map(function (e) { return e.prefixo; }).sort(cmpTxt);
    var status = COD_LISTA.map(function (c) { return { codigo: c, rotulo: ROTULOS[c] }; });
    var motivos = dados.motivos.map(function (m) { return { id: m.id, nome: m.nome }; });
    motivos.push({ id: SEM_JUSTIFICATIVA, nome: 'Sem justificativa' });
    return { fiscais: fiscais, equipes: equipes, status: status, motivos: motivos };
  }

  P.metricas = { calcular: calcular, opcoes: opcoes, equipesDoFiscal: equipesDoFiscal, diasAtivos: diasAtivos, ROTULOS: ROTULOS, SEM_JUSTIFICATIVA: SEM_JUSTIFICATIVA };
})();
