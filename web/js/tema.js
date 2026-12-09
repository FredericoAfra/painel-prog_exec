(function(){
  var CHAVE = 'execucao.tema', raiz = document.documentElement;
  function doUrl(){
    var m = /[?&]tema=(claro|escuro)/.exec(location.search);
    return m ? (m[1] === 'claro' ? 'light' : 'dark') : null;
  }
  function salvo(){ try { return localStorage.getItem(CHAVE); } catch(e){ return null; } }
  function atual(){
    var t = raiz.getAttribute('data-theme');
    if (t) return t;
    return (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
  }
  var ini = doUrl() || salvo();
  if (ini === 'light' || ini === 'dark') raiz.setAttribute('data-theme', ini);
  document.addEventListener('DOMContentLoaded', function(){
    var b = document.getElementById('btn-tema');
    if (!b) return;
    b.addEventListener('click', function(){
      var n = atual() === 'dark' ? 'light' : 'dark';
      raiz.setAttribute('data-theme', n);
      try { localStorage.setItem(CHAVE, n); } catch(e){}
    });
  });
})();
