#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cyberMap · AI 版图星图生成器（/constellation/）

回答一个其它页面都不回答的问题：**站内项目之间的关联长什么样**。
把 17 个常设分类当作星系簇（按 4 个父分组分臂），把站点当作簇内亮星，
用「同标签共现」画跨簇连线，构建期一次性算好 SVG 坐标与连线，前端零请求。
动效（星闪 / 流光 / 星尘自转 / 赛博态流星）全部为纯 CSS 动画、构建期确定性
参数、不用 JS 生成节点，可暂停、遵循 prefers-reduced-motion，幂等不变。

与其它产物正交：采纳时间线是时间曲线，对比矩阵是同类并排表，版图雷达是
缺口矩阵，开放数据层是全量目录；这里只做「关系网络」视角。

设计约束（与 build_coverage.py / build_timeline.py 同口径）
----------------------------------------------------------
* 零新增依赖、零新增网络探测：只读 webstack.yml（经 build_data.collect）；
  坐标、连线、图例全部构建期算好，前端零请求。
* 只读数据源：绝不改写 webstack.yml 及任何 daily/data 产物。
* 幂等：不写生成时间戳；基准日取站内最新收录日；所有 set / dict 迭代显式
  sorted，PYTHONHASHSEED 漂移下字节一致；原子写入；--check 只校验不写文件。
* 连线只取站内既有标签共现（>= MIN_COOC 条），不臆造关联、不伪造方向。
* 赛博态遵循设计稿 05 号板（仅 body.night 生效，经典态零改动），
  顶栏接 /css/cm-unified-header.css 的 cm-u-* 契约，SECTION 10 HUD。
* 靠 _config.yml 的 ``skip_render: constellation/**`` 原样发布，不改主题。

由用户级 skill `cybermap-daily` 的 add 在每日收录成功后自动调用（置于
build_coverage 之后，第 14 步）；也可手动：

    python scripts/build_constellation.py --repo <repo>
    python scripts/build_constellation.py --repo <repo> --check

退出码：0 成功；1 数据/参数/写入错误（stdout 输出 JSON 诊断）。
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

try:
    from build_data import collect as collect_sites
    from build_daily import SITE_URL_DEFAULT
except Exception as exc:  # pragma: no cover
    print(json.dumps({"ok": False, "error": f"无法复用站内生成器规则：{exc}"},
                     ensure_ascii=False))
    sys.exit(1)

SITE_URL = SITE_URL_DEFAULT.rstrip("/")
OUT_REL = Path("source/constellation/index.html")
SCHEMA = 1
FALLBACK_TAG = "AI 应用"        # infer_tags 兜底标签，不代表真实方向，不参与共现
MIN_COOC = 3                    # 标签共现 >= 3 才画跨簇连线，控制图密度
MAX_LINKS = 48                  # 连线总量上限，取共现数最高者（密度控制）
STARS_PER_CAT = 3               # 每个分类最多展示的亮星（按验证/新鲜度排序）
TOP_TAG_LINKS = 12              # 标签图例展示的 Top 标签数

# SVG 画布（viewBox 坐标，响应式缩放）
VB_W, VB_H = 1200, 760
CX, CY = VB_W / 2, VB_H / 2
R_RX = 470                      # 椭圆长轴：分类簇横向铺开半径
R_RY = 280                      # 椭圆短轴：分类簇纵向铺开半径
R_STAR = 34                     # 簇内亮星散布半径

CM_HEX = ('<svg viewBox="0 0 32 32" aria-hidden="true">'
          '<path d="M16 2 28 9v14l-12 7L4 23V9z" fill="none" stroke="currentColor" stroke-width="2"/>'
          '<path d="M16 8 23 12v8l-7 4-7-4v-8z" fill="currentColor" opacity=".25"/></svg>')

# 分类星系配色（按父分组，赛博NEON-C/M + 辅助色；经典态用同一组但降饱和）
GROUP_COLORS = {
    "AI 工具箱": "#00e5ff",
    "AI 创作与发现": "#ff2ea6",
    "AI 开发与智能体": "#39ff88",
    "AI 资源与社区": "#ffb020",
}


def parse_day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- 数据准备
def build_graph(payload: dict) -> dict:
    """构建分类簇、亮星与标签共现连线；基准日取站内最新收录日。"""
    sites = payload["sites"]
    categories = payload["categories"]
    if not sites or not categories:
        raise ValueError("站内站点或分类为空，无法构建星图")

    dated = [d for d in (parse_day(s.get("date")) for s in sites) if d is not None]
    ref_day = max(dated) if dated else None

    # 父分组稳定排序，分类在组内按 key 稳定排序，保证布局确定性
    groups = sorted({c["group"] for c in categories})
    by_group: dict[str, list[dict]] = defaultdict(list)
    for c in categories:
        by_group[c["group"]].append(c)
    for g in by_group:
        by_group[g].sort(key=lambda c: c["key"])

    by_cat: dict[str, list[dict]] = defaultdict(list)
    for s in sites:
        by_cat[s["category"]].append(s)

    # 分类簇中心：17 个簇沿椭圆均匀铺开（按父分组连续排列），
    # 避免早期的 4 扇区分臂导致中心标签重叠；同组配色仍体现旋臂归属。
    cat_centers: dict[str, tuple[float, float]] = {}
    ordered_cats = [c for g in groups for c in by_group[g]]
    cat_index = {c["key"]: i for i, c in enumerate(ordered_cats)}
    for i, c in enumerate(ordered_cats):
        angle = -math.pi / 2 + 2 * math.pi * i / len(ordered_cats)
        x = CX + R_RX * math.cos(angle)
        y = CY + R_RY * math.sin(angle)
        cat_centers[c["key"]] = (x, y)

    # 亮星：每分类取 Top N，排序键稳定（有验证优先→stars 高优先→日期新优先→name）
    def star_rank(s: dict):
        v = s.get("verified") or {}
        return (
            0 if v else 1,
            -(v.get("stars") or 0),
            -((parse_day(s.get("date")) or date.min).toordinal()),
            s["name"],
        )

    stars: list[dict] = []
    star_id = 0
    for c in sorted(categories, key=lambda c: c["key"]):
        cx, cy = cat_centers[c["key"]]
        members = sorted(by_cat.get(c["key"], []), key=star_rank)[:STARS_PER_CAT]
        for i, s in enumerate(members):
            # 黄金角散布，同分类内亮度按名次递减
            angle = i * 2.399963229728653 + cat_index[c["key"]] * 0.37
            radius = R_STAR * (0.45 + 0.55 * math.sqrt((i + 1) / max(1, len(members))))
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            v = s.get("verified") or {}
            stars.append({
                "id": f"s{star_id}", "name": s["name"], "url": s["url"],
                "cat": c["key"], "cat_name": c["name"], "group": c["group"],
                "x": round(x, 1), "y": round(y, 1),
                "r": round(4.6 - i * 0.5, 1),
                "stars": v.get("stars"), "color": GROUP_COLORS.get(c["group"], "#00e5ff"),
                "tags": sorted(t for t in set(s.get("tags") or []) if t and t != FALLBACK_TAG),
            })
            star_id += 1

    # 簇内连线：亮星 → 所属分类中心（细虚线）
    spokes = []
    for st in stars:
        cx, cy = cat_centers[st["cat"]]
        spokes.append({"x1": round(cx, 1), "y1": round(cy, 1),
                       "x2": st["x"], "y2": st["y"], "color": st["color"]})

    # 标签共现连线：标签在站内既有站点中出现 >= MIN_COOC 次才算强方向；
    # 再在「带该标签的亮星」之间连跨分类边（亮星是代表，不是全量）。
    tag_total: Counter = Counter()
    for s in sites:
        for t in sorted(set(s.get("tags") or [])):
            if t and t != FALLBACK_TAG:
                tag_total[t] += 1
    tag_stars: dict[str, list[dict]] = defaultdict(list)
    for st in stars:
        for t in st["tags"]:
            tag_stars[t].append(st)

    edge_score: Counter = Counter()
    edge_tag: dict[tuple[str, str], str] = {}
    for tag in sorted(tag_stars):
        if tag_total[tag] < MIN_COOC:
            continue
        group = tag_stars[tag]
        # 同分类多颗亮星只保留一颗代表（Star 高者），避免同簇自连刷边
        best_by_cat: dict[str, dict] = {}
        for st in group:
            cur = best_by_cat.get(st["cat"])
            if cur is None or (-(st["stars"] or 0), st["name"]) < (-(cur["stars"] or 0), cur["name"]):
                best_by_cat[st["cat"]] = st
        reps = [best_by_cat[k] for k in sorted(best_by_cat)]
        for i in range(len(reps)):
            for j in range(i + 1, len(reps)):
                a, b = reps[i], reps[j]
                key = tuple(sorted((a["id"], b["id"])))
                # 一对亮星可能因多个标签相连，取共现次数最高的标签作主标签
                edge_score[key] += 1
                if edge_score[key] == 1 or tag_total[tag] > tag_total.get(edge_tag.get(key), 0):
                    edge_tag[key] = tag

    link_pool = []
    for (a_id, b_id), shared in edge_score.items():
        tag = edge_tag[(a_id, b_id)]
        a = next(st for st in stars if st["id"] == a_id)
        b = next(st for st in stars if st["id"] == b_id)
        link_pool.append({
            "a": a_id, "b": b_id, "x1": a["x"], "y1": a["y"],
            "x2": b["x"], "y2": b["y"], "tag": tag,
            "score": tag_total[tag], "shared": shared,
            "cross_group": a["group"] != b["group"],
            "color": "#ff2ea6" if a["group"] != b["group"] else "#00e5ff",
        })
    # 稳定排序：标签全站共现数降序 → 跨组优先 → 两颗星 id 升序
    link_pool.sort(key=lambda l: (-l["score"], not l["cross_group"], l["a"], l["b"]))
    links = link_pool[:MAX_LINKS]

    # 标签图例：按参与连线的标签在站内的总条目数排序（只用站内既有标签）
    tag_weight: Counter = Counter()
    for l in links:
        tag_weight[l["tag"]] = l["score"]
    top_tags = [t for t, _ in sorted(tag_weight.items(), key=lambda kv: (-kv[1], kv[0]))[:TOP_TAG_LINKS]]

    stats = {
        "categories": len(categories), "sites": len(sites), "stars": len(stars),
        "groups": len(groups), "links": len(links),
        "tags": len(tag_weight), "shown_tags": len(top_tags),
        "ref_day": ref_day.isoformat() if ref_day else None,
        "min_cooc": MIN_COOC,
    }
    return {
        "stats": stats, "categories": categories, "groups": groups,
        "cat_centers": cat_centers, "stars": stars, "spokes": spokes,
        "links": links, "top_tags": top_tags,
        "tag_weight": dict(tag_weight),
    }


# ---------------------------------------------------------------- 页面渲染
def unified_nav(active: str = "/constellation/") -> tuple[str, str]:
    links = [('/', '首页'), ('/daily/', '每日速递'), ('/weekly/', '周报'), ('/rank/', '插件榜'),
             ('/data/', '开放数据'), ('/recipes/', '配方库'),
             ('/compare/', '对比矩阵'), ('/picker/', '选型罗盘'),
             ('/timeline/', '采纳时间线'), ('/coverage/', '版图缺口雷达'),
             ('/constellation/', 'AI 版图星图'), ('/uptime/', '可用性账本'), ('/posts/', '技术文章'), ('/models/', '模型雷达'),
             ('/tools/', '自研工具'), ('/learn/', '学习中心'), ('/about/', '关于')]
    parts = []
    for href, label in links:
        cls = 'is-active' if href == active else ''
        parts.append(f'<a href="{href}"' + (f' class="{cls}"' if cls else '') + f'>{label}</a>')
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
 --online:#16a34a;--idle:#d97706;
 --mono:ui-monospace,"SFMono-Regular",monospace;
 --glow-a:rgba(56,189,248,.20);--glow-b:rgba(167,139,250,.18);
 --shadow:0 4px 18px rgba(19,32,62,.055);
}
body.night{
 /* 设计稿 05 号板：VOID/SURFACE/EDGE/NEON-C/NEON-M/ONLINE/IDLE/TEXT */
 --bg:#05070b;--surface:rgba(11,18,27,.82);--solid:#0b121b;
 --border:rgba(18,48,63,.9);--border2:#12303f;
 --text:#e6f5ff;--soft:#b7c9df;--muted:#8ba0bd;
 --accent:#00e5ff;--accent2:#ff2ea6;--chip:rgba(0,229,255,.12);
 --online:#39ff88;--idle:#ffb020;
 --mono:"CM Mono","JetBrains Mono",monospace;
 --glow-a:rgba(0,229,255,.13);--glow-b:rgba(255,46,166,.11);
 --shadow:0 8px 28px rgba(0,0,0,.45);
}
html{scroll-behavior:smooth}
body{margin:0;font-family:"Inter",-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",sans-serif;
 color:var(--text);background:var(--bg);
 background-image:radial-gradient(900px 600px at 8% -8%,var(--glow-a),transparent 62%),
 radial-gradient(800px 560px at 96% 4%,var(--glow-b),transparent 60%);
 background-attachment:fixed;line-height:1.65;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
.wrap{max-width:1180px;margin:0 auto;padding:0 clamp(16px,4vw,40px)}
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
.hero p{margin:0;color:var(--soft);font-size:15px;max-width:840px}
.tag{display:inline-block;padding:3px 10px;border-radius:20px;background:var(--chip);
 color:var(--accent);font-size:12px;margin-bottom:14px}
.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:8px 0 30px}
.stat{border:1px solid var(--border);border-radius:14px;background:var(--surface);
 box-shadow:var(--shadow);padding:14px 16px}
.stat b{display:block;font-size:23px;line-height:1.2;color:var(--accent)}
.stat span{font-size:12px;color:var(--muted)}
section.panel{border:1px solid var(--border);border-radius:14px;background:var(--surface);
 box-shadow:var(--shadow);padding:20px 22px;margin:0 0 22px}
.panel h2{font-size:19px;margin:0 0 6px;font-weight:600}
.panel .note{margin:0 0 14px;color:var(--muted);font-size:12px}
/* 星图 */
.mapwrap{position:relative;width:100%;border:1px solid var(--border);border-radius:12px;
 background:radial-gradient(ellipse at 50% 45%,var(--chip),transparent 66%);overflow:hidden}
.mapwrap svg{display:block;width:100%;height:auto}
.spark{opacity:.42;stroke-width:1;stroke-dasharray:2 4}
.link{opacity:.5;stroke-width:1.1}
.star{cursor:pointer}
.star:hover circle{stroke-width:2.5}
.star text{font-size:9px;fill:var(--soft);font-family:var(--mono);paint-order:stroke;
 stroke:var(--bg);stroke-width:2.4px}
.cluster text{font-size:12px;font-weight:600;fill:var(--text);font-family:var(--mono);
 paint-order:stroke;stroke:var(--bg);stroke-width:3px}
.cluster .halo{opacity:.1}
.legend{display:flex;flex-wrap:wrap;gap:7px;margin-top:14px}
.legend span{font-size:11px;border:1px solid var(--border2);border-radius:11px;
 padding:2px 9px;color:var(--muted)}
.legend b{color:var(--accent2);font-weight:600}
.tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.tile{border:1px solid var(--border);border-radius:11px;background:var(--solid);padding:13px 15px;min-width:0}
.tile h3{margin:0 0 5px;font-size:14px}
.tile p{margin:0;font-size:11.5px;color:var(--soft);line-height:1.55}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;vertical-align:middle}
.foot{padding:30px 0 50px;color:var(--muted);font-size:12px;border-top:1px solid var(--border);margin-top:30px}
@media(max-width:760px){.stats{grid-template-columns:repeat(2,1fr)}.tiles{grid-template-columns:1fr}.hero{padding-top:38px}}
/* ---- 设计稿 05 号板：AI 版图星图赛博态（仅 body.night 生效，经典态零改动） ---- */
.dy-ct-design-only{display:none!important}
body.night .dy-ct-design-only{display:flex!important}
body.night::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:9999;
 background:repeating-linear-gradient(0deg,rgba(0,0,0,.12) 0 1px,transparent 1px 3px);opacity:.42}
body.night .top{top:28px;background:rgba(11,18,27,.9);border-bottom:1px solid #12303f}
body.night .top .brand,body.night .top .spacer{display:none}
body.night .top .brand.cm-u-brand{display:inline-flex!important}
body.night .btn{border-radius:2px;border-color:#12303f;background:rgba(11,18,27,.86);
 font-family:var(--mono);font-size:11px;letter-spacing:.05em}
body.night .btn:hover{color:var(--accent2);border-color:var(--accent2)}
body.night .tag{border-radius:2px;font-family:var(--mono);font-size:10px;letter-spacing:.1em}
body.night .hero h1{font-family:"CM Orbitron",sans-serif;font-weight:900;
 font-size:clamp(30px,3.4vw,44px);letter-spacing:-.02em}
body.night .hero p{font-size:13px;color:var(--muted)}
body.night .stat,body.night section.panel{border-radius:3px;border-color:#12303f}
body.night .stat b{font-family:"CM Orbitron",sans-serif;font-weight:900}
body.night .panel h2{font-family:"CM Chakra","Chakra Petch",sans-serif;font-weight:600}
body.night .note,body.night .star text,body.night .cluster text{font-family:"CM Chakra","Chakra Petch",sans-serif}
body.night .mapwrap{border-radius:3px;border-color:#12303f;
 background:radial-gradient(ellipse at 50% 45%,rgba(0,229,255,.07),transparent 66%)}
body.night .legend span,body.night .tile{border-radius:2px;font-family:var(--mono)}
@media (prefers-reduced-motion:reduce){body.night::after{background:none}}
/* ---- 动态星图：构建期确定性参数 + 纯 CSS 动画，前端零请求、可暂停 ---- */
@keyframes ct-twinkle{0%,100%{opacity:.38;transform:scale(.82)}50%{opacity:1;transform:scale(1.12)}}
@keyframes ct-halo-pulse{0%,100%{transform:scale(.78);opacity:.05}50%{transform:scale(1.22);opacity:.2}}
@keyframes ct-flow{from{stroke-dashoffset:0}to{stroke-dashoffset:-318}}
@keyframes ct-dust-drift{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}
@keyframes ct-meteor{0%{opacity:0;transform:translate(0,0)}6%{opacity:.95}55%{opacity:.8}100%{opacity:0;transform:translate(300px,170px)}}
.ct-star-core{transform-box:fill-box;transform-origin:center;animation:ct-twinkle var(--tw,4s) ease-in-out infinite alternate}
.ct-halo{transform-box:fill-box;transform-origin:center;animation:ct-halo-pulse var(--hp,6s) ease-in-out infinite}
.ct-flowline{stroke-dasharray:9 150;stroke-linecap:round;animation:ct-flow var(--fd,10s) linear infinite;pointer-events:none;opacity:.85}
.ct-dust{transform-box:view-box;transform-origin:__CT_CX__px __CT_CY__px;animation:ct-dust-drift 260s linear infinite}
.ct-meteor{display:none;animation:ct-meteor var(--mt,14s) linear infinite;animation-delay:var(--md,0s)}
body.night .ct-meteor{display:block}
.ct-motion-btn{margin-left:8px}
.mapwrap.ct-paused *,.mapwrap.ct-paused{animation-play-state:paused!important}
/* 经典态：流星隐藏（保持静止版式），星闪/流光/星尘为低强度动效，不改配色与布局 */
@media (prefers-reduced-motion:reduce){
 .ct-star-core,.ct-halo,.ct-flowline,.ct-dust,.ct-meteor{animation:none!important}
 .ct-halo{opacity:.1}
}
"""
PAGE_CSS = PAGE_CSS.replace("__CT_CX__", str(int(CX))).replace("__CT_CY__", str(int(CY)))


def _stardust(count: int = 72, seed: int = 20261221) -> str:
    """确定性深空星尘：固定 seed 的线性同余，跨 PYTHONHASHSEED 字节一致。"""
    dots = []
    x = seed
    for _ in range(count):
        x = (1103515245 * x + 12345) & 0x7fffffff
        cx = 14 + (x % (VB_W - 28))
        x = (1103515245 * x + 12345) & 0x7fffffff
        cy = 14 + (x % (VB_H - 28))
        x = (1103515245 * x + 12345) & 0x7fffffff
        r = 0.4 + (x % 9) / 10
        dots.append(f'<circle cx="{cx}" cy="{cy}" r="{r:.1f}" fill="#00e5ff" opacity=".28"/>')
    return f'<g class="ct-dust">{"".join(dots)}</g>'


def render_html(graph: dict, warnings: list[str]) -> str:
    e = html.escape
    s = graph["stats"]
    stars = graph["stars"]

    # 背景层：确定性深空星尘（整体缓慢旋转）
    stardust = _stardust()

    # 簇内连线
    spokes = "".join(
        f'<line class="spark" x1="{p["x1"]}" y1="{p["y1"]}" x2="{p["x2"]}" y2="{p["y2"]}" stroke="{p["color"]}"/>'
        for p in graph["spokes"])

    # 跨簇共现连线（粗细按共现数）+ 叠加流光（沿边跑的光点，确定性时长）
    link_lines, flow_lines = [], []
    for i, l in enumerate(graph["links"]):
        w = min(3.2, 0.9 + l["score"] * 0.18)
        link_lines.append(
            f'<line class="link" x1="{l["x1"]}" y1="{l["y1"]}" x2="{l["x2"]}" y2="{l["y2"]}" '
            f'stroke="{l["color"]}" stroke-width="{w:.1f}">'
            f'<title>{e(l["tag"])} · 共现 {l["score"]} 条</title></line>')
        fd = 7.0 + (i % 6) * 0.9
        flow_lines.append(
            f'<line class="ct-flowline" x1="{l["x1"]}" y1="{l["y1"]}" x2="{l["x2"]}" y2="{l["y2"]}" '
            f'stroke="{l["color"]}" stroke-width="{min(2.6, w + 0.6):.1f}" '
            f'style="--fd:{fd:.1f}s;animation-delay:-{(i % 7) * 0.63:.1f}s"/>')
    links = "".join(link_lines) + "".join(flow_lines)

    # 分类簇中心（halo 呼吸脉冲，参数按分类序确定性推导）
    centers = []
    for i, c in enumerate(graph["categories"]):
        x, y = graph["cat_centers"][c["key"]]
        color = GROUP_COLORS.get(c["group"], "#00e5ff")
        hp = 5.0 + (i % 4) * 0.9
        centers.append(
            f'    <g class="cluster"><circle class="halo ct-halo" cx="{x:.1f}" cy="{y:.1f}" r="26" fill="{color}" '
            f'style="--hp:{hp:.1f}s;animation-delay:-{(i % 5) * 0.72:.1f}s"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{color}" opacity=".85"/>'
            f'<text x="{x:.1f}" y="{y - 12:.1f}" text-anchor="middle">{e(c["name"])}</text></g>')
    centers_html = "\n".join(centers)

    # 亮星（可点击到站内项目；闪烁参数按星序确定性推导，错峰呼吸）
    star_nodes = []
    for i, st in enumerate(stars):
        label = st["name"].split("/")[-1]
        if len(label) > 15:
            label = label[:14] + "…"
        stars_txt = f' · ★{st["stars"]}' if st.get("stars") else ""
        tw = 3.0 + (i % 5) * 0.62
        star_nodes.append(
            f'    <a class="star" href="{e(st["url"])}" target="_blank" rel="noopener">'
            f'<circle class="ct-star-core" cx="{st["x"]}" cy="{st["y"]}" r="{st["r"]}" fill="{st["color"]}" '
            f'stroke="{st["color"]}" stroke-width="1" style="--tw:{tw:.2f}s;animation-delay:-{(i % 7) * 0.55:.2f}s">'
            f'<title>{e(st["name"])} · {e(st["cat_name"])}{stars_txt}</title></circle>'
            f'<text x="{st["x"] + st["r"] + 3:.1f}" y="{st["y"] + 3:.1f}">{e(label)}</text></a>')
    stars_html = "\n".join(star_nodes)

    # 流星（仅赛博态显示，固定轨迹与时长，确定性）
    meteors = (
        f'<g class="ct-meteor" style="--mt:13s;--md:-2.4s"><line x1="120" y1="70" x2="158" y2="98" '
        f'stroke="{GROUP_COLORS["AI 工具箱"]}" stroke-width="1.6" stroke-linecap="round"/></g>'
        f'<g class="ct-meteor" style="--mt:19s;--md:-9.1s"><line x1="820" y1="120" x2="852" y2="143" '
        f'stroke="{GROUP_COLORS["AI 开发与智能体"]}" stroke-width="1.4" stroke-linecap="round"/></g>'
        f'<g class="ct-meteor" style="--mt:23s;--md:-15.6s"><line x1="430" y1="250" x2="460" y2="271" '
        f'stroke="{GROUP_COLORS["AI 创作与发现"]}" stroke-width="1.3" stroke-linecap="round"/></g>')

    # 图例：分组色点 + Top 共现标签
    group_legend = "".join(
        f'<span><i class="dot" style="background:{GROUP_COLORS.get(g, "#00e5ff")}"></i>{e(g)}</span>'
        for g in graph["groups"])
    tag_legend = "".join(
        f'<span><b>{e(t)}</b> ×{graph["tag_weight"][t]}</span>' for t in graph["top_tags"])

    # 分组摘要卡（构建期统计）
    group_tiles = []
    for g in graph["groups"]:
        cats = [c for c in graph["categories"] if c["group"] == g]
        gstars = [st for st in stars if st["group"] == g]
        glinks = sum(1 for l in graph["links"]
                     if any(st["id"] in (l["a"], l["b"]) and st["group"] == g for st in stars))
        group_tiles.append(
            f'      <div class="tile"><h3><i class="dot" style="background:{GROUP_COLORS.get(g, "#00e5ff")}"></i>{e(g)}</h3>'
            f'<p>{len(cats)} 个分类 · 星图展示 {len(gstars)} 颗亮星 · 参与 {glinks} 条跨簇连线。</p></div>')

    warn_html = (f'<p class="note">数据降级提示：{e("；".join(warnings))}</p>'
                 if warnings else "")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI 版图星图 · cyberMap</title>
<meta name="description" content="cyberMap AI 版图星图：17 个常设分类作星系簇、站内项目作亮星、标签共现作跨簇连线，构建期算好的动态关系网络图（星闪/流光/星尘自转），前端零请求、可暂停。">
<meta name="theme-color" content="#4f46e5">
<link rel="icon" href="/favicon.ico">
<link rel="canonical" href="{SITE_URL}/constellation/">
<style>@font-face{{font-family:"CM Orbitron";src:url("/fonts/cm-orbitron-latin.woff2") format("woff2");font-style:normal;font-weight:400 900;font-display:swap}}@font-face{{font-family:"CM Chakra";src:url("/fonts/cm-chakra-600-latin.woff2") format("woff2");font-style:normal;font-weight:600;font-display:swap}}@font-face{{font-family:"CM Mono";src:url("/fonts/cm-jetbrains-latin.woff2") format("woff2");font-style:normal;font-weight:400 700;font-display:swap}}</style>
<script>try{{if(document.cookie.split('; ').indexOf('night=1')>=0)document.documentElement.classList.add('night')}}catch(e){{}}</script>
<style>{PAGE_CSS}</style><link rel="stylesheet" href="/css/cm-unified-header.css"><script src="/js/cm-unified-header.js"></script>
</head>
<body>
<div class="cm-hudbar cm-design-only dy-ct-design-only cm-u-hud cm-u-only" id="dyCtHud"><span class="cm-hudbar-dot" aria-hidden="true"></span><span class="cm-hudbar-status">SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.13</span><span class="cm-hudbar-metrics">LAT 27.4ms · SECTION 10 // CONSTELLATION · {s['groups']} ARMS · {s['categories']} SECTORS · {s['stars']} STARS · {s['links']} LINKS · REF {e(s['ref_day'] or '—')}</span><span class="cm-hudbar-clock">--:--:--</span><span class="cm-hudbar-tz">UTC+8</span></div>
<header class="top navbar user-info-navbar cm-u-nav">
  <div class="brand">cyberMap / constellation</div>
  {UNIFIED_BRAND}
  {UNIFIED_LINKS}
  <div class="spacer"></div>
  <span class="cm-u-util">
  <a class="btn" href="/coverage/">看版图缺口雷达</a>
  <button class="btn" id="themeBtn" type="button">切换主题</button>
  </span>
</header>
<div class="wrap">
  <section class="hero">
    <div class="tag">Constellation · 分类 × 标签共现关系网 · 随每日收录自动重建</div>
    <h1>AI 版图星图</h1>
    <p>每天收录回答「今天多了什么」，采纳时间线回答「往哪长」，版图雷达回答「缺什么」，这张星图回答「站内的项目彼此怎么连」。{s['categories']} 个常设分类沿椭圆铺开为星系簇、按 {s['groups']} 个父分组配色，簇内亮星取每类有验证、Star 高、收录新的代表项目；跨簇连线只画站内既有标签共现 ≥ {s['min_cooc']} 条的真实关联。全部坐标与连线在构建期算好，前端零请求、零新增探测。</p>
  </section>
{warn_html}
  <section class="stats">
    <div class="stat"><b>{s['groups']}</b><span>旋臂（父分组）</span></div>
    <div class="stat"><b>{s['categories']}</b><span>星系簇（分类）</span></div>
    <div class="stat"><b>{s['stars']}</b><span>亮星（代表项目）</span></div>
    <div class="stat"><b>{s['links']}</b><span>跨簇共现连线</span></div>
  </section>
  <section class="panel" id="ct-map">
    <h2>站内关系网络</h2>
    <p class="note">点按亮星直达项目；悬停可看名称、分类与 Star。虚线为同簇归属，实线为跨簇标签共现（越粗共现越多）；星闪、流光与星尘自转均为纯 CSS 动画，可暂停、遵循系统「减少动态效果」设置。基准日 {e(s['ref_day'] or '—')}，站内 {s['sites']} 条中选出 {s['stars']} 颗代表亮星。</p>
    <div class="mapwrap" id="ctMapWrap">
      <svg viewBox="0 0 {VB_W} {VB_H}" role="img" aria-label="cyberMap 站内分类与标签共现关系星图">
{stardust}
{spokes}
{links}
{centers_html}
{stars_html}
{meteors}
      </svg>
    </div>
    <div class="legend">{group_legend}<button class="btn ct-motion-btn" id="ctMotionBtn" type="button" aria-pressed="false">⏸ 暂停动画</button></div>
  </section>
  <section class="panel" id="ct-tags">
    <h2>驱动连线的方向标签</h2>
    <p class="note">只统计参与跨簇连线的站内既有标签（已排除兜底「{FALLBACK_TAG}」），数字为该标签贡献的共现连线权重。共现表示两个不同分类的项目都带此标签，不代表项目之间存在依赖或推荐关系。</p>
    <div class="legend">{tag_legend or '<span>暂无满足阈值的共现标签</span>'}</div>
  </section>
  <section class="panel" id="ct-groups">
    <h2>旋臂概览</h2>
    <p class="note">同一父分组的分类共享配色；跨组连线用洋红，同组跨类连线用青色，便于一眼看出方向交叉。</p>
    <div class="tiles">
{chr(10).join(group_tiles)}
    </div>
  </section>
  <section class="panel" id="ct-method">
    <h2>口径与边界</h2>
    <p class="note">分类与条目来自 webstack.yml，标签来自 build_daily 的 infer_tags，Star 与验证状态来自 verify.json 证据，基准日取站内最新收录日（不用系统当天，保证幂等）。亮星是「每类一个有验证、Star 高、收录新」的代表，不是全量项目；跨簇连线要求两个不同分类的项目共享同一标签且共现 ≥ {s['min_cooc']} 条，最多 {MAX_LINKS} 条，避免把偶然重合画成强关联。想看某个方向的全部项目请前往开放数据层，想看同类并排请前往对比矩阵，想看哪些方向该补请前往版图缺口雷达。</p>
  </section>
  <section class="foot">
    AI 版图星图只做站内既有证据的关系聚合，不新增网络请求、不改写任何数据源；与采纳时间线（时间曲线）、对比矩阵（同类横排）、版图雷达（缺口矩阵）、开放数据层（全量目录）各自独立。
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
  var motionBtn=document.getElementById('ctMotionBtn');
  var mapWrap=document.getElementById('ctMapWrap');
  if(motionBtn&&mapWrap){{
    motionBtn.addEventListener('click',function(){{
      var paused=mapWrap.classList.toggle('ct-paused');
      motionBtn.textContent=paused?'▶ 继续动画':'⏸ 暂停动画';
      motionBtn.setAttribute('aria-pressed',paused?'true':'false');
    }});
  }}
}})();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------- 校验 / 写入
def validate(graph: dict, html_text: str) -> list[str]:
    markers = ("CONSTELLATION", "AI 版图星图", "站内关系网络",
               "驱动连线的方向标签", "旋臂概览", "口径与边界",
               "ct-star-core", "ct-flowline", "ct-dust", "ctMotionBtn")
    for marker in markers:
        if marker not in html_text:
            raise ValueError(f"index.html 缺少关键内容：{marker}")
    for anchor in ("ct-map", "ct-tags", "ct-groups", "ct-method"):
        if f'id="{anchor}"' not in html_text:
            raise ValueError(f"index.html 缺少锚点 {anchor}")
    if html_text.count('class="star"') != len(graph["stars"]):
        raise ValueError("亮星数量与统计不一致")
    if not graph["stars"]:
        raise ValueError("星图没有任何亮星")
    return [f"schema={SCHEMA}", f"groups={graph['stats']['groups']}",
            f"categories={graph['stats']['categories']}",
            f"stars={graph['stats']['stars']}",
            f"links={graph['stats']['links']}"]


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 cyberMap /constellation/ AI 版图星图")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1],
                    help="cyberMap 仓库根目录")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args()

    repo = args.repo.resolve()
    try:
        payload, warnings = collect_sites(repo)
        graph = build_graph(payload)
        html_text = render_html(graph, warnings)
        checks = validate(graph, html_text)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1

    result = {"ok": True, "stats": graph["stats"], "checks": checks,
              "warnings": warnings, "outputs": [str(OUT_REL)],
              "top_tags": graph["top_tags"]}
    if args.check:
        print(json.dumps({**result, "check_only": True}, ensure_ascii=False, indent=2))
        return 0

    try:
        atomic_write(repo / OUT_REL, html_text)
        if (repo / OUT_REL).read_text(encoding="utf-8") != html_text:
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
