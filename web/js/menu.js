// Menu lateral: (1) retrair/expandir (só ícones x ícones + nomes), escolha salva no navegador;
// (2) a "ilha" do item selecionado desliza entre as opções: estica para cobrir origem e destino e encolhe no destino.
(function () {
  var P = (window.PAINEL = window.PAINEL || {});
  var html = document.documentElement;
  var nav = document.querySelector('.menu-lateral');
  var btn = document.getElementById('btn-menu');
  var ilha = document.getElementById('menu-ilha');
  var itens = document.getElementById('menu-itens');

  // ---- retrair / expandir
  if (btn) {
    var recolhido = false;
    try { recolhido = localStorage.getItem('painel.menu') === 'recolhido'; } catch (e) { /* sem armazenamento: começa expandido */ }
    var aplicar = function () {
      if (recolhido) html.setAttribute('data-menu', 'recolhido'); else html.removeAttribute('data-menu');
      var rotulo = recolhido ? 'Expandir menu' : 'Retrair menu';
      btn.setAttribute('aria-expanded', recolhido ? 'false' : 'true');
      btn.setAttribute('aria-label', rotulo);
      btn.title = rotulo;
    };
    aplicar();
    btn.addEventListener('click', function () {
      recolhido = !recolhido;
      aplicar();
      try { localStorage.setItem('painel.menu', recolhido ? 'recolhido' : 'aberto'); } catch (e) { /* ignora */ }
    });
  }

  // ---- ilha
  var primeira = true, t1 = null, t2 = null;
  var reduz = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };

  function pos(topo, altura) {
    ilha.style.top = topo + 'px';
    ilha.style.height = altura + 'px';
    ilha.dataset.y = topo;
    ilha.dataset.h = altura;
  }

  function atualizarIlha() {
    if (!nav || !ilha || !itens) return;
    var ativo = itens.querySelector('.menu-item[aria-current="page"]');
    if (!ativo) return;
    nav.setAttribute('data-ilha', '');
    clearTimeout(t1); clearTimeout(t2);
    // a classe entra ANTES de ler a geometria: ler offsetTop força o cálculo de estilo, e a troca de cor do texto
    // (aria-current acabou de mudar) precisa já nascer com o atraso de .menu-animando
    if (!primeira && !reduz.matches) nav.classList.add('menu-animando');
    var y = ativo.offsetTop, h = ativo.offsetHeight;
    if (primeira || reduz.matches || ilha.dataset.y === undefined) { // sem animação: primeira vez ou movimento reduzido
      ilha.style.transition = 'none';
      pos(y, h);
      void ilha.offsetHeight;
      ilha.style.transition = '';
      nav.classList.remove('menu-animando');
      primeira = false;
      return;
    }
    var y0 = parseFloat(ilha.dataset.y), h0 = parseFloat(ilha.dataset.h);
    if (y0 === y && h0 === h) { nav.classList.remove('menu-animando'); return; }
    var topo = Math.min(y0, y), base = Math.max(y0 + h0, y + h);
    pos(topo, base - topo);                       // fase 1: estica até cobrir os dois itens
    t1 = setTimeout(function () { pos(y, h); }, 160);   // fase 2: encolhe no item de destino
    t2 = setTimeout(function () { nav.classList.remove('menu-animando'); }, 560);
  }

  window.addEventListener('resize', function () { primeira = true; atualizarIlha(); });
  P.menu = { atualizarIlha: atualizarIlha };
})();
