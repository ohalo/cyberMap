/* cyberMap 全站顶栏 HUD 时钟：与首页 injectHudBar() 同源，
   独立页（daily/weekly/data/compare/recipes/picker/tools）共用。
   只更新 .cm-hudbar-clock 的文本，不改动任何其它节点。 */
(function () {
  function tick() {
    var d = new Date();
    var pad = function (n) { return ('0' + n).slice(-2); };
    var text = pad(d.getHours()) + ':' + pad(d.getMinutes()) + ':' + pad(d.getSeconds());
    var nodes = document.querySelectorAll('.cm-hudbar-clock');
    for (var i = 0; i < nodes.length; i++) nodes[i].textContent = text;
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { tick(); setInterval(tick, 1000); });
  } else {
    tick(); setInterval(tick, 1000);
  }
})();
