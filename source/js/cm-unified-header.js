/* cyberMap 全站顶栏 HUD 时钟：与首页 injectHudBar() 同源，
   独立页（daily/weekly/data/compare/recipes/picker/tools）共用。
   只更新 .cm-hudbar-clock 的文本，不改动任何其它节点。 */
(function () {
  if (window.__cmHeaderClockBooted) return;
  window.__cmHeaderClockBooted = true;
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

/* ==========================================================================
   cyberMap 赛博态分组导航（05 号板）
   --------------------------------------------------------------------------
   设计原则：不改动原 15 个 <a> 的 HTML（线上核对链 grep 依赖它们），
   只在 body.night 下由 CSS 隐藏平铺链接，并把它们重新组织为
   「3 常驻 + 全部栏目 4 组下拉 + ⌘K 命令面板」。经典态零改动。
   分组与常驻只按 path 映射，入口清单始终以 DOM 里的 17 个 <a> 为准，
   以后加入口只需改导航数组，菜单自动跟随。幂等：about 页可能重复加载。
   2026-12-25：全部栏目纳入 /weekly/（周报，03 数据情报）与 /models/（模型雷达，01 探索发现）。
   ========================================================================== */
(function () {
  if (window.__cmNavMenuBooted) return;
  window.__cmNavMenuBooted = true;

  var GROUPS = [
    { num: '01', en: 'EXPLORE', cn: '探索发现', paths: ['/posts/', '/models/', '/learn/', '/constellation/'] },
    { num: '02', en: 'TOOLKIT', cn: '工具方法', paths: ['/recipes/', '/compare/', '/picker/', '/tools/'] },
    { num: '03', en: 'INTELLIGENCE', cn: '数据情报', paths: ['/data/', '/coverage/', '/uptime/', '/weekly/'] },
    { num: '04', en: 'SYSTEM', cn: '站点系统', paths: ['/timeline/', '/about/', '/daily/', '/rank/', '/'] }
  ];
  var PERSIST = ['/', '/daily/', '/rank/'];
  var DESC = {
    '/': '导航矩阵与全站入口', '/daily/': '今日收录与质量回执', '/rank/': 'Agent 插件生态排名',
    '/posts/': '原创实测文落地页', '/models/': '每日模型发布雷达', '/learn/': '大模型课件与文档', '/constellation/': '分类星系关联图',
    '/recipes/': '场景化工具组合', '/compare/': '同类项目多维横评', '/picker/': '四步问答匹配工具',
    '/tools/': '本站开发的实用工具', '/data/': '结构化目录与 OPML', '/coverage/': '分类覆盖与饥饿诊断',
    '/uptime/': '站点健康快照趋势', '/weekly/': '每周收录与增长回顾', '/timeline/': '收录历史与节奏', '/about/': '站点说明与联系'
  };
  var GROUP_OF = {};
  GROUPS.forEach(function (g) { g.paths.forEach(function (p) { GROUP_OF[p] = g; }); });

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function directLinks(node) {
    var out = [];
    for (var i = 0; i < node.children.length; i++) {
      var c = node.children[i];
      if (c.tagName === 'A') {
        var href = c.getAttribute('href') || '';
        out.push({ href: href, name: (c.textContent || '').trim(),
                   active: /(^|\s)is-active(\s|$)/.test(c.className || '') });
      }
    }
    return out;
  }
  function findNav() {
    var nodes = document.querySelectorAll('.cm-site-links, .cm-u-links');
    for (var i = 0; i < nodes.length; i++) {
      if (nodes[i].querySelector('.cm-navx-persist')) return null; // 已增强
      var links = directLinks(nodes[i]);
      if (links.length >= 12) return { box: nodes[i], links: links };
    }
    return null;
  }
  function normPath(href) {
    var p = (href || '').split('?')[0].split('#')[0];
    if (p.charAt(0) !== '/') return '';
    if (p.length > 1) p = p.replace(/\/+$/, '') + '/';
    return p;
  }

  function enhance(found) {
    var box = found.box, links = found.links;
    box.classList.add('cm-nav-enhanced');

    var byPath = {};
    links.forEach(function (l) { byPath[normPath(l.href)] = l; });
    function pill(p) {
      var l = byPath[p];
      if (!l) return '';
      return '<a href="' + esc(l.href) + '"' + (l.active ? ' class="is-active"' : '') + '>' + esc(l.name) + '</a>';
    }

    /* ---- 3 个常驻入口 ---- */
    var persist = document.createElement('span');
    persist.className = 'cm-navx-persist';
    persist.innerHTML = PERSIST.map(pill).join('');
    box.appendChild(persist);

    /* ---- 全部栏目：4 组下拉 ---- */
    var menu = document.createElement('span');
    menu.className = 'cm-navx-menu';
    var grid = GROUPS.map(function (g) {
      var items = g.paths.map(function (p, i) {
        var l = byPath[p];
        if (!l) return '';
        return '<a class="cm-navx-item' + (l.active ? ' is-active' : '') + '" href="' + esc(l.href) + '">' +
          '<span class="n">' + ('0' + (i + 1)).slice(-2) + '</span>' +
          '<span class="t"><b>' + esc(l.name) + '</b><small>' + esc(p) + '</small></span></a>';
      }).join('');
      return '<div class="cm-navx-group"><h4>' + g.num + ' <em>' + g.en + '</em> ' + g.cn + '</h4>' + items + '</div>';
    }).join('');
    menu.innerHTML =
      '<button class="cm-navx-btn" type="button" aria-expanded="false" aria-label="展开全部栏目">全部栏目 <b>▾</b></button>' +
      '<div class="cm-navx-mega"><div class="cm-navx-mega-grid">' + grid + '</div>' +
      '<div class="cm-navx-mega-foot"><span>' + links.length + ' <b>LINKS</b> / ' + GROUPS.length + ' <b>GROUPS</b></span>' +
      '<span class="hint">快速直达 <kbd>⌘ K</kbd></span></div></div>';
    box.appendChild(menu);

    /* ---- ⌘K 搜索按钮 ---- */
    var search = document.createElement('span');
    search.className = 'cm-navx-search-wrap';
    search.innerHTML = '<button class="cm-navx-btn cm-navx-open" type="button" aria-label="打开栏目搜索">' +
      '<span>⌕</span><span class="lbl">搜索站点</span><kbd>⌘K</kbd></button>';
    box.appendChild(search);

    /* ---- 命令面板（全站只注入一次）---- */
    if (!document.getElementById('cmNavxPanel')) {
      var panel = document.createElement('div');
      panel.id = 'cmNavxPanel';
      panel.className = 'cm-navx-panel';
      panel.innerHTML =
        '<div class="cm-navx-panel-box" role="dialog" aria-modal="true" aria-label="栏目搜索">' +
        '<div class="cm-navx-panel-head"><span class="pf">⌕</span>' +
        '<input type="text" placeholder="搜索栏目名称或路径，如「雷达」或 /uptime/" autocomplete="off">' +
        '<kbd>ESC</kbd></div>' +
        '<div class="cm-navx-panel-count">' + links.length + ' COMMANDS</div>' +
        '<div class="cm-navx-panel-list"></div>' +
        '<div class="cm-navx-panel-foot"><span><kbd>↑</kbd><kbd>↓</kbd> 选择</span><span><kbd>↵</kbd> 打开</span><span><kbd>ESC</kbd> 关闭</span></div>' +
        '</div>';
      document.body.appendChild(panel);
      wirePanel(panel, links);
      wireKeys(panel);
    }

    var btn = menu.querySelector('.cm-navx-btn');
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      var open = menu.classList.toggle('open');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    document.addEventListener('click', function (e) {
      if (!menu.contains(e.target)) {
        menu.classList.remove('open');
        btn.setAttribute('aria-expanded', 'false');
      }
    });
  }

  function wirePanel(panel, links) {
    var input = panel.querySelector('input');
    var list = panel.querySelector('.cm-navx-panel-list');
    var count = panel.querySelector('.cm-navx-panel-count');
    var sel = 0, shown = [];

    function render(q) {
      q = (q || '').trim().toLowerCase();
      shown = links.filter(function (it) {
        var p = normPath(it.href), g = GROUP_OF[p];
        return !q || it.name.toLowerCase().indexOf(q) >= 0 || p.toLowerCase().indexOf(q) >= 0 ||
          (DESC[p] || '').toLowerCase().indexOf(q) >= 0 || (g ? g.cn : '').indexOf(q) >= 0;
      });
      if (sel >= shown.length) sel = 0;
      count.textContent = shown.length + ' COMMANDS';
      if (!shown.length) {
        list.innerHTML = '<div class="cm-navx-panel-empty">无匹配栏目 · 试试「雷达」或 /uptime/</div>';
        return;
      }
      var out = '', lastG = '';
      shown.forEach(function (it, i) {
        var p = normPath(it.href), g = GROUP_OF[p] || { cn: '其它', en: 'OTHER' };
        if (g.cn !== lastG) {
          lastG = g.cn;
          out += '<div class="cm-navx-panel-group">' + esc(g.en.toUpperCase()) + ' // ' + esc(g.cn) + '</div>';
        }
        out += '<a class="cm-navx-cmd' + (i === sel ? ' sel' : '') + '" href="' + esc(it.href) + '">' +
          '<span class="cn">' + ('0' + (i + 1)).slice(-2) + '</span>' +
          '<span class="nc">' + esc(it.name) + '</span>' +
          '<span class="pd">' + esc(p) + ' · ' + esc(DESC[p] || '') + '</span>' +
          '<span class="ar">↵</span></a>';
      });
      list.innerHTML = out;
    }
    panel.addEventListener('input', function () { sel = 0; render(input.value); });
    list.addEventListener('mouseover', function (e) {
      var it = e.target.closest('.cm-navx-cmd');
      if (!it) return;
      var idx = Number(it.getAttribute('data-i'));
      if (isNaN(idx)) {
        var all = list.querySelectorAll('.cm-navx-cmd');
        for (var i = 0; i < all.length; i++) if (all[i] === it) { idx = i; break; }
      }
      if (idx === sel) return;
      sel = idx;
      var all2 = list.querySelectorAll('.cm-navx-cmd');
      for (var j = 0; j < all2.length; j++) all2[j].classList.toggle('sel', j === sel);
    });
    list.addEventListener('click', function (e) {
      var it = e.target.closest('.cm-navx-cmd');
      if (it) panel.classList.remove('show'); // 让浏览器正常导航
    });
    panel.addEventListener('click', function (e) { if (e.target === panel) panel.classList.remove('show'); });
    panel._render = render;
    panel._input = input;
    panel._move = function (d) {
      if (!shown.length) return;
      sel = (sel + d + shown.length) % shown.length;
      render(input.value);
      var cur = list.querySelector('.cm-navx-cmd.sel');
      if (cur && cur.scrollIntoView) cur.scrollIntoView({ block: 'nearest' });
    };
    panel._enter = function () {
      var it = list.querySelector('.cm-navx-cmd.sel');
      if (it) location.href = it.getAttribute('href');
    };
    render('');
  }

  function wireKeys(panel) {
    document.addEventListener('keydown', function (e) {
      if (!document.body || !document.body.classList.contains('night')) return;
      var k = (e.key || '').toLowerCase();
      if ((e.metaKey || e.ctrlKey) && k === 'k') {
        e.preventDefault();
        panel.classList.add('show');
        panel._input.value = '';
        panel._render('');
        setTimeout(function () { panel._input.focus(); }, 30);
      } else if (k === 'escape') {
        panel.classList.remove('show');
        var menus = document.querySelectorAll('.cm-navx-menu.open');
        for (var i = 0; i < menus.length; i++) menus[i].classList.remove('open');
      } else if (panel.classList.contains('show')) {
        if (k === 'arrowdown') { e.preventDefault(); panel._move(1); }
        else if (k === 'arrowup') { e.preventDefault(); panel._move(-1); }
        else if (k === 'enter') { e.preventDefault(); panel._enter(); }
      }
    });
    document.addEventListener('click', function (e) {
      var b = e.target.closest && e.target.closest('.cm-navx-open');
      if (!b || !document.body.classList.contains('night')) return;
      e.preventDefault(); e.stopPropagation();
      panel.classList.add('show');
      panel._input.value = '';
      panel._render('');
      setTimeout(function () { panel._input.focus(); }, 30);
    });
  }

  function boot() {
    var found = findNav();
    if (found) { enhance(found); return; }
    if (document.readyState === 'complete' || document.readyState === 'interactive') {
      // Hexo 页的 links 由 cybermap.js 在 DOMContentLoaded 注入，轮询等它出现
      var tries = 0;
      var timer = setInterval(function () {
        var f = findNav();
        if (f) { clearInterval(timer); enhance(f); }
        else if (++tries > 60) clearInterval(timer); // 3s 后放弃，不影响页面
      }, 50);
    } else {
      document.addEventListener('DOMContentLoaded', boot);
    }
  }
  boot();
})();
