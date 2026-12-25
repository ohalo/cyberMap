#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cyberMap · AI 工具情景配方库生成器（/recipes/）

把人工审核的情景配方（source/_data/recipes.yml）渲染成「做某件事用哪几个
站内项目」的静态页：每条配方给出 2~4 个步骤、每步的角色与理由，并直接复用
build_data.collect 的站点数据（名称/描述/分类/健康/stars/收录日期）。

设计约束（与 build_compare.py 同口径）
------------------------------------
* 零新增依赖、零新增网络探测：只读 webstack.yml 与 recipes.yml，全部字段来自
  站内既有证据；配方里不允许写 stars / 健康态等会过期的数据。
* 人工审核：配方文案与步骤来源在 recipes.yml；生成器只做 URL 命中与渲染，
  未收录的步骤会让该配方整体跳过并给出 warning，绝不展示死链或臆造站点。
* 只读数据源：绝不改写 webstack.yml 及任何 daily/data 产物。
* 幂等：产物不写生成时间戳，同样输入产出字节一致；原子写入。
* 赛博态遵循设计稿 05 号板（仅 body.night 生效，经典态零改动），
  顶栏接 /css/cm-unified-header.css 的 cm-u-* 契约。
* 靠 _config.yml 的 ``skip_render: recipes/**`` 原样发布，不改主题。

由用户级 skill `cybermap-daily` 的 add 在每日收录成功后自动调用（置于
build_daily 之后、build_seo 之前，让 sitemap 同步登记）；也可手动：

    python scripts/build_recipes.py --repo <repo>
    python scripts/build_recipes.py --repo <repo> --check

退出码：0 成功；1 数据/参数/写入错误（stdout 输出 JSON 诊断）。
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from pathlib import Path

try:
    import yaml
except ImportError as exc:  # pragma: no cover
    print(json.dumps({"ok": False, "error": f"缺少 PyYAML：{exc}"}, ensure_ascii=False))
    sys.exit(1)

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

try:
    from build_data import collect as collect_sites
    from build_daily import SITE_URL_DEFAULT, norm_url
except Exception as exc:  # pragma: no cover
    print(json.dumps({"ok": False, "error": f"无法复用 build_data/build_daily 规则：{exc}"},
                     ensure_ascii=False))
    sys.exit(1)

SITE_URL = SITE_URL_DEFAULT.rstrip("/")
RECIPES_REL = Path("source/_data/recipes.yml")
OUT_DIR = Path("source/recipes")
INDEX_REL = OUT_DIR / "index.html"

SCHEMA = 1
MIN_STEPS = 2
MAX_STEPS = 4

CM_HEX = ('<svg viewBox="0 0 32 32" aria-hidden="true">'
          '<path d="M16 2 28 9v14l-12 7L4 23V9z" fill="none" stroke="currentColor" stroke-width="2"/>'
          '<path d="M16 8 23 12v8l-7 4-7-4v-8z" fill="currentColor" opacity=".25"/></svg>')


# ---------------------------------------------------------------- 数据准备
def load_recipes(repo: Path) -> tuple[list[dict], list[str]]:
    """读取并做结构校验；结构错误直接抛 ValueError 由 main 汇总。"""
    path = repo / RECIPES_REL
    if not path.is_file():
        raise FileNotFoundError(f"找不到配方数据 {RECIPES_REL}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"recipes.yml 解析失败：{exc}") from exc
    if not isinstance(data, dict) or data.get("version") != SCHEMA:
        raise ValueError(f"recipes.yml version 必须为 {SCHEMA}")
    raw = data.get("recipes")
    if not isinstance(raw, list) or not raw:
        raise ValueError("recipes.yml 缺少非空 recipes 列表")

    out: list[dict] = []
    seen: set[str] = set()
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"第 {i+1} 条配方不是映射")
        rid = str(item.get("id") or "").strip()
        title = str(item.get("title") or "").strip()
        scene = str(item.get("scene") or "").strip()
        if not rid or not title or not scene:
            raise ValueError(f"第 {i+1} 条配方缺少 id/title/scene")
        if rid in seen:
            raise ValueError(f"配方 id 重复：{rid}")
        seen.add(rid)
        steps = item.get("steps")
        if not isinstance(steps, list) or not (MIN_STEPS <= len(steps) <= MAX_STEPS):
            raise ValueError(f"配方 {rid} 的步骤数必须在 {MIN_STEPS}~{MAX_STEPS} 之间")
        norm_steps = []
        for j, step in enumerate(steps):
            if not isinstance(step, dict) or not step.get("url"):
                raise ValueError(f"配方 {rid} 第 {j+1} 步缺少 url")
            norm_steps.append({
                "url": str(step["url"]).strip(),
                "role": str(step.get("role") or "步骤").strip(),
                "why": str(step.get("why") or "").strip(),
            })
        tags = item.get("tags") or []
        if not isinstance(tags, list):
            raise ValueError(f"配方 {rid} 的 tags 必须是列表")
        out.append({"id": rid, "title": title, "scene": scene,
                    "tags": [str(t) for t in tags][:4], "steps": norm_steps})
    return out, []


def resolve(raw: list[dict], sites: list[dict]) -> tuple[list[dict], list[str]]:
    """只保留所有步骤都能在站内命中的配方；未命中给 warning 并跳过整条。"""
    index: dict[str, dict] = {}
    for s in sites:
        index.setdefault(norm_url(s["url"]), s)
    kept: list[dict] = []
    warnings: list[str] = []
    for r in raw:
        steps = []
        missing = []
        for n, st in enumerate(r["steps"], 1):
            site = index.get(norm_url(st["url"]))
            if site is None:
                missing.append(f"第 {n} 步 {st['url']}")
                continue
            steps.append({**st, "site": site})
        if missing:
            warnings.append(f"配方 {r['id']} 跳过：站内未收录 " + "、".join(missing))
            continue
        kept.append({**r, "steps": steps})
    if not kept:
        raise ValueError("没有任何配方的全部步骤都能在站内命中")
    return kept, warnings


def unified_nav(active: str = "/recipes/") -> tuple[str, str]:
    links = [('/', '首页'), ('/daily/', '每日速递'), ('/weekly/', '周报'), ('/rank/', '插件榜'),
             ('/data/', '开放数据'), ('/recipes/', '配方库'),
             ('/compare/', '对比矩阵'), ('/picker/', '选型罗盘'),
             ('/timeline/', '采纳时间线'), ('/coverage/', '版图缺口雷达'), ('/constellation/', 'AI 版图星图'), ('/uptime/', '可用性账本'), ('/posts/', '技术文章'), ('/models/', '模型雷达'),
             ('/tools/', '自研工具'), ('/learn/', '学习中心'), ('/about/', '关于')]
    parts = []
    for item in links:
        href, label = item[0], item[1]
        extra = item[2] if len(item) > 2 else ''
        _act = href == active
        cls = ('is-active ' if _act else '') + extra
        parts.append(f'<a href="{href}" class="{cls.strip()}">{label}</a>' if cls.strip() else f'<a href="{href}">{label}</a>')
    brand = ('<a class="brand cm-site-brand cm-design-only cm-u-brand cm-u-only" href="/" aria-label="cyberMap 首页">'
             + CM_HEX + '<b><i>cyber</i><em> MAP</em></b></a>')
    nav = '<nav class="cm-site-links cm-design-only cm-u-links cm-u-only" aria-label="全站导航">' + ''.join(parts) + '</nav>'
    return brand, nav


UNIFIED_BRAND, UNIFIED_LINKS = unified_nav()

PAGE_CSS = r"""
*,*::before,*::after{box-sizing:border-box}
:root{
 --bg:#f4f7fc;--surface:rgba(255,255,255,.86);--solid:#fff;
 --border:rgba(15,23,42,.09);--border2:rgba(15,23,42,.15);
 --text:#1b2436;--soft:#45526b;--muted:#6b7790;
 --accent:#4f46e5;--accent2:#06b6d4;--chip:rgba(79,70,229,.09);
 --glow-a:rgba(56,189,248,.20);--glow-b:rgba(167,139,250,.18);
 --shadow:0 4px 18px rgba(19,32,62,.055);
 --online:#16a34a;--idle:#d97706;--down:#dc2626;
}
body.night{
 /* 设计稿 05 号板：VOID/SURFACE/EDGE/NEON-C/NEON-M/ONLINE/IDLE/TEXT */
 --bg:#05070b;--surface:rgba(11,18,27,.82);--solid:#0b121b;
 --border:rgba(18,48,63,.9);--border2:#12303f;
 --text:#e6f5ff;--soft:#b7c9df;--muted:#8ba0bd;
 --accent:#00e5ff;--accent2:#ff2ea6;--chip:rgba(0,229,255,.12);
 --glow-a:rgba(0,229,255,.13);--glow-b:rgba(255,46,166,.11);
 --shadow:0 8px 28px rgba(0,0,0,.45);
 --online:#39ff88;--idle:#ffb020;--down:#ff5c5c;
}
html{scroll-behavior:smooth}
body{margin:0;font-family:"Inter",-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",sans-serif;
 color:var(--text);background:var(--bg);
 background-image:radial-gradient(900px 600px at 8% -8%,var(--glow-a),transparent 62%),
 radial-gradient(800px 560px at 96% 4%,var(--glow-b),transparent 60%);
 background-attachment:fixed;line-height:1.65;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
.wrap{max-width:980px;margin:0 auto;padding:0 clamp(16px,4vw,40px)}
.top{position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:14px;
 padding:12px clamp(16px,4vw,40px);background:var(--surface);
 border-bottom:1px solid var(--border);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px)}
.top .brand{font-weight:600;font-size:15px}
.top .spacer{flex:1}
.btn{display:inline-flex;align-items:center;gap:6px;padding:7px 13px;border-radius:9px;
 border:1px solid var(--border2);background:var(--solid);font-size:13px;color:var(--soft);cursor:pointer}
.btn:hover{color:var(--accent);border-color:var(--accent)}
.hero{padding:56px 0 26px}
.hero h1{margin:0 0 12px;font-size:30px;font-weight:600;letter-spacing:-.02em}
.hero p{margin:0;color:var(--soft);font-size:15px;max-width:780px}
.tag{display:inline-block;padding:3px 10px;border-radius:20px;background:var(--chip);
 color:var(--accent);font-size:12px;margin-bottom:14px}
.rail{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0 34px}
.rail a{padding:5px 11px;border-radius:8px;border:1px solid var(--border2);
 background:var(--solid);font-size:12px;color:var(--soft)}
.rail a:hover{color:var(--accent);border-color:var(--accent)}
.rcp{background:var(--surface);border:1px solid var(--border);border-radius:14px;
 box-shadow:var(--shadow);margin:0 0 30px;overflow:hidden}
.rcp-head{padding:18px 20px 14px;border-bottom:1px solid var(--border)}
.rcp-head h2{margin:0 0 6px;font-size:19px;font-weight:600}
.rcp-head .scene{margin:0;color:var(--soft);font-size:13px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.chips span{font-size:11px;color:var(--accent);background:var(--chip);padding:2px 9px;border-radius:14px}
.steps{list-style:none;margin:0;padding:6px 20px 18px}
.step{display:grid;grid-template-columns:34px 1fr;gap:14px;padding:15px 0;border-bottom:1px solid var(--border)}
.step:last-child{border-bottom:0}
.step .no{width:30px;height:30px;border-radius:50%;display:flex;align-items:center;justify-content:center;
 border:1px solid var(--accent);color:var(--accent);font-size:12px;font-weight:700;
 font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.step .role{font-size:14px;font-weight:600;margin-bottom:4px}
.step .why{margin:0 0 8px;color:var(--soft);font-size:13px}
.step .site{display:inline-flex;flex-wrap:wrap;align-items:center;gap:8px;
 padding:7px 11px;border:1px solid var(--border2);border-radius:9px;background:var(--solid);font-size:12px}
.step .site:hover{border-color:var(--accent)}
.step .site b{color:var(--accent)}
.step .meta{color:var(--muted);font-size:11px}
.step .desc{color:var(--muted);font-size:11px;max-width:520px}
.badge{display:inline-block;padding:1px 7px;border-radius:10px;font-size:10px;margin-left:6px;
 border:1px solid var(--border2);color:var(--muted)}
.badge.ok{color:var(--online)} .badge.down{color:var(--down)} .badge.un{color:var(--idle)}
.foot{padding:30px 0 50px;color:var(--muted);font-size:12px;border-top:1px solid var(--border)}
@media(max-width:720px){.step{grid-template-columns:28px 1fr;gap:10px}.hero{padding-top:38px}}
/* ---- 设计稿 05 号板：配方库赛博态（仅 body.night 生效，经典态零改动） ---- */
.dy-rcp-design-only{display:none!important}
body.night .dy-rcp-design-only{display:flex!important}
body.night::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:9999;
 background:repeating-linear-gradient(0deg,rgba(0,0,0,.12) 0 1px,transparent 1px 3px);opacity:.42}
body.night .top{top:28px;background:rgba(11,18,27,.9);border-bottom:1px solid #12303f}
body.night .top .brand,body.night .top .spacer{display:none}
body.night .top .brand.cm-u-brand{display:inline-flex!important}
body.night .btn{display:inline-flex;border-radius:2px;border-color:#12303f;
 background:rgba(11,18,27,.86);font-family:"CM Mono","JetBrains Mono",monospace;
 font-size:11px;letter-spacing:.05em}
body.night .btn:hover{color:var(--accent2);border-color:var(--accent2)}
body.night .wrap{max-width:1180px}
body.night .tag{border-radius:2px;font-family:"CM Mono","JetBrains Mono",monospace;
 font-size:10px;letter-spacing:.1em;color:var(--accent)}
body.night .hero h1{font-family:"CM Orbitron",sans-serif;font-weight:900;
 font-size:clamp(30px,3.4vw,44px);letter-spacing:-.02em}
body.night .hero p{font-size:13px;color:var(--muted)}
body.night .rail a{border-radius:2px;border-color:#12303f;background:rgba(11,18,27,.86);
 font-family:"CM Mono","JetBrains Mono",monospace;font-size:11px;letter-spacing:.04em}
body.night .rcp{border-radius:3px;border-color:#12303f}
body.night .rcp-head h2{font-family:"CM Chakra","Chakra Petch",sans-serif;font-weight:600;letter-spacing:.02em}
body.night .chips span{border-radius:2px;font-family:"CM Mono","JetBrains Mono",monospace;font-size:10px;letter-spacing:.08em}
body.night .step .no{border-radius:2px;font-family:"CM Mono","JetBrains Mono",monospace}
body.night .step .role{font-family:"CM Chakra","Chakra Petch",sans-serif}
body.night .step .site{border-radius:2px;border-color:#12303f;background:#0b121b}
body.night .step .site b{font-family:"CM Chakra","Chakra Petch",sans-serif}
@media (prefers-reduced-motion:reduce){body.night::after{background:none}}
"""


def health_badge(h: str | None) -> str:
    if h == "ok":
        return '<span class="badge ok">在线</span>'
    if h == "down":
        return '<span class="badge down">失效</span>'
    if h == "unverified":
        return '<span class="badge un">未复检</span>'
    return ""


def fmt_stars(v) -> str:
    if v is None:
        return ""
    try:
        return f"★{int(v):,}"
    except (TypeError, ValueError):
        return ""


def render_html(recipes: list[dict], stats: dict) -> str:
    e = html.escape
    rail = "".join(f'<a href="#rcp-{i:02d}">{e(r["title"])}</a>'
                   for i, r in enumerate(recipes))
    sections = []
    for i, r in enumerate(recipes):
        steps = []
        for n, st in enumerate(r["steps"], 1):
            s = st["site"]
            v = s.get("verified") or {}
            meta = " · ".join(x for x in (fmt_stars(v.get("stars")),
                                          s.get("category_name"),
                                          "收录 " + s["date"] if s.get("date") else "") if x)
            steps.append(f"""        <li class="step">
          <span class="no">{n:02d}</span>
          <div>
            <div class="role">{e(st['role'])}</div>
            <p class="why">{e(st['why'])}</p>
            <a class="site" href="{e(s['url'])}" target="_blank" rel="noopener">
              <b>{e(s['name'])}</b>{health_badge(s.get('health'))}
              <span class="meta">{e(meta)}</span>
            </a>
            <div class="desc">{e(s['description'])}</div>
          </div>
        </li>""")
        chips = "".join(f"<span>{e(t)}</span>" for t in r["tags"])
        sections.append(f"""  <section class="rcp" id="rcp-{i:02d}">
    <div class="rcp-head">
      <h2>{e(r['title'])}</h2>
      <p class="scene">{e(r['scene'])}</p>
      <div class="chips">{chips}</div>
    </div>
    <ol class="steps">
{chr(10).join(steps)}
    </ol>
  </section>""")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI 工具情景配方库 · cyberMap</title>
<meta name="description" content="cyberMap 情景配方库：把全站 AI 工具按具体场景串成 2-4 步可执行方案，每步给出角色、理由与站内验证证据。">
<meta name="theme-color" content="#4f46e5">
<link rel="icon" href="/favicon.ico">
<link rel="canonical" href="{SITE_URL}/recipes/">
<style>@font-face{{font-family:"CM Orbitron";src:url("/fonts/cm-orbitron-latin.woff2") format("woff2");font-style:normal;font-weight:400 900;font-display:swap}}@font-face{{font-family:"CM Chakra";src:url("/fonts/cm-chakra-600-latin.woff2") format("woff2");font-style:normal;font-weight:600;font-display:swap}}@font-face{{font-family:"CM Mono";src:url("/fonts/cm-jetbrains-latin.woff2") format("woff2");font-style:normal;font-weight:400 700;font-display:swap}}</style>
<script>try{{if(document.cookie.split('; ').indexOf('night=1')>=0)document.documentElement.classList.add('night')}}catch(e){{}}</script>
<style>{PAGE_CSS}</style><link rel="stylesheet" href="/css/cm-unified-header.css"><script src="/js/cm-unified-header.js"></script>
</head>
<body>
<div class="cm-hudbar cm-design-only dy-rcp-design-only cm-u-hud cm-u-only" id="dyRcpHud"><span class="cm-hudbar-dot" aria-hidden="true"></span><span class="cm-hudbar-status">SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.11</span><span class="cm-hudbar-metrics">LAT 27.4ms · SECTION 06 // RECIPE LIBRARY · {stats['recipes']} RECIPES · {stats['steps']} STEPS</span><span class="cm-hudbar-clock">--:--:--</span><span class="cm-hudbar-tz">UTC+8</span></div>
<header class="top navbar user-info-navbar cm-u-nav">
  <div class="brand">cyberMap / recipes</div>
  {UNIFIED_BRAND}
  {UNIFIED_LINKS}
  <div class="spacer"></div>
  <span class="cm-u-util">
  <a class="btn" href="/data/">开放数据</a>
  <button class="btn" id="themeBtn" type="button">切换主题</button>
  </span>
</header>
<div class="wrap">
  <section class="hero">
    <div class="tag">Recipe library · 人工审核 · 随每日收录自动重建</div>
    <h1>AI 工具情景配方库</h1>
    <p>工具清单回答「有什么」，配方回答「怎么做」。这里收录 {stats['recipes']} 条具体场景，每条给出 2-4 步站内项目组合、每步的角色与选择理由。项目名、stars、健康态与收录日期全部来自站内既有验证证据，零额外探测。</p>
    <nav class="rail" aria-label="配方导航">{rail}</nav>
  </section>
{chr(10).join(sections)}
  <section class="foot">
    配方步骤由人工审核的 source/_data/recipes.yml 定义 · 只引用站内已收录项目，未命中则整条跳过 · stars 以 api.github.com 实探证据为准 · 健康态来自站点存活复检。
  </section>
</div>
<script>
(function(){{
  function isNight(){{return document.cookie.split('; ').indexOf('night=1')>=0}}
  function apply(){{document.body.classList.toggle('night',isNight())}}
  apply();
  document.getElementById('themeBtn').addEventListener('click',function(){{
    document.cookie='night='+(isNight()?'0':'1')+';path=/;max-age=31536000';
    apply();
  }});
}})();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------- 校验 / 写入
def validate(recipes: list[dict], html_text: str, expected_steps: int) -> list[str]:
    if not recipes:
        raise ValueError("没有任何可展示的配方")
    for marker in ("RECIPE LIBRARY", "情景配方库", "选择理由"):
        if marker not in html_text:
            raise ValueError(f"index.html 缺少关键内容：{marker}")
    for i in range(len(recipes)):
        if f'id="rcp-{i:02d}"' not in html_text:
            raise ValueError(f"index.html 缺少配方锚点 rcp-{i:02d}")
    if html_text.count('class="step"') != expected_steps:
        raise ValueError("渲染步骤数与数据步骤数不符")
    return [f"schema={SCHEMA}", f"recipes={len(recipes)}", f"steps={expected_steps}"]


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 cyberMap /recipes/ 情景配方库")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1],
                    help="cyberMap 仓库根目录")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args()

    repo = args.repo.resolve()
    try:
        payload, warnings = collect_sites(repo)
        raw, _ = load_recipes(repo)
        recipes, resolve_warn = resolve(raw, payload["sites"])
        warnings = list(warnings) + resolve_warn
        stats = {"recipes": len(recipes),
                 "steps": sum(len(r["steps"]) for r in recipes),
                 "all_sites": payload["counts"]["sites"],
                 "skipped": len(raw) - len(recipes)}
        html_text = render_html(recipes, stats)
        checks = validate(recipes, html_text, stats["steps"])
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1

    result = {"ok": True, "stats": stats,
              "recipes": [r["title"] for r in recipes],
              "checks": checks, "warnings": warnings,
              "outputs": [str(INDEX_REL)]}
    if args.check:
        print(json.dumps({**result, "check_only": True}, ensure_ascii=False, indent=2))
        return 0

    try:
        atomic_write(repo / INDEX_REL, html_text)
        if (repo / INDEX_REL).read_text(encoding="utf-8") != html_text:
            raise ValueError("回读内容与校验副本不一致")
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"写入失败：{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1

    result["bytes"] = {"index.html": len(html_text.encode("utf-8"))}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
