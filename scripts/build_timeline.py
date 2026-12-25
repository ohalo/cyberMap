#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cyberMap · 站点采纳时间线生成器（/timeline/）

把 19 天 297 条 verify 证据与逐日采纳日期沉淀为一条「这个导航站最近在往
哪些方向长」的增长视图：近 7/30 天累计采纳曲线 + Top 方向标签累计曲线 +
最近采纳日新站地图 + 逐日采纳节奏 + 收录质量回执。回答的是「趋势」，与
周报（按周文字回顾）、对比矩阵（横向并排）、选型罗盘（单次决策）正交。

设计约束（与 build_compare.py / build_picker.py 同口径）
------------------------------------------------------
* 零新增依赖、零新增网络探测：只读 webstack.yml（经 build_data.collect）、
  source/daily/verify.json；曲线与表格全部在构建期算好，前端零请求。
* 只读数据源：绝不改写 webstack.yml 及任何 daily/data 产物。
* 幂等：产物不写生成时间戳（基准日取站内最新收录日），同样输入字节一致；
  原子写入；--check 只校验不写文件。
* 优雅降级：verify.json 缺失时漏斗区降级为「暂无数据」，不阻断页面产出。
* 赛博态遵循设计稿 05 号板（仅 body.night 生效，经典态零改动），
  顶栏接 /css/cm-unified-header.css 的 cm-u-* 契约。
* 靠 _config.yml 的 ``skip_render: timeline/**`` 原样发布，不改主题。

由用户级 skill `cybermap-daily` 的 add 在每日收录成功后自动调用（置于
build_picker 之后）；也可手动：

    python scripts/build_timeline.py --repo <repo>
    python scripts/build_timeline.py --repo <repo> --check

退出码：0 成功；1 数据/参数/写入错误（stdout 输出 JSON 诊断）。
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from collections import Counter
from datetime import date, timedelta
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
OUT_REL = Path("source/timeline/index.html")
VERIFY_REL = Path("source/daily/verify.json")
SCHEMA = 1
WINDOW_DAYS = 30
FUNNEL_DAYS = 7
TOP_TAGS = 6
# 「AI 应用」是 infer_tags 的兜底标签，不代表实际方向，从方向曲线里排除；
# 仍计入全量累计曲线与按日采纳计数。
FALLBACK_TAG = "AI 应用"

# 方向曲线的配色：classic 与 night 两套 CSS 变量同名，自动随主题切换。
SERIES_VARS = ("--accent", "--accent2", "--online", "--idle", "--muted", "--down")

CM_HEX = ('<svg viewBox="0 0 32 32" aria-hidden="true">'
          '<path d="M16 2 28 9v14l-12 7L4 23V9z" fill="none" stroke="currentColor" stroke-width="2"/>'
          '<path d="M16 8 23 12v8l-7 4-7-4v-8z" fill="currentColor" opacity=".25"/></svg>')


# ---------------------------------------------------------------- 数据准备
def parse_day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def load_verify(repo: Path) -> tuple[dict, list[str]]:
    """读取 verify.json；缺失或损坏时降级为空漏斗，不阻断页面。"""
    path = repo / VERIFY_REL
    if not path.is_file():
        return {"days": {}, "evidence": {}, "totals": {}}, ["verify.json 缺失，漏斗区降级"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("verify.json 顶层不是对象")
        return data, []
    except Exception as exc:  # noqa: BLE001
        return ({"days": {}, "evidence": {}, "totals": {}},
                [f"verify.json 读取失败（{type(exc).__name__}），漏斗区降级"])


def build_series(sites: list[dict], verify: dict) -> dict:
    """构建 30 天累计序列、方向标签序列、逐日明细、最近采纳日新站。"""
    dated = [(parse_day(s.get("date")), s) for s in sites]
    dated = [(d, s) for d, s in dated if d is not None]
    if not dated:
        raise ValueError("站内没有带采纳日期的条目，无法构建时间线")
    ref_day = max(d for d, _ in dated)
    start = ref_day - timedelta(days=WINDOW_DAYS - 1)

    # 逐日新增（窗口内）与全量累计（窗口起点之前采纳的计入基数）
    base_count = sum(1 for d, _ in dated if d < start)
    daily_counts = Counter(d for d, _ in dated if start <= d <= ref_day)
    days = [start + timedelta(days=i) for i in range(WINDOW_DAYS)]
    cumulative, running = [], base_count
    for d in days:
        running += daily_counts.get(d, 0)
        cumulative.append(running)

    # 方向标签：排除兜底标签，取窗口内 + 历史累计总量 Top 6
    tag_counter: Counter = Counter()
    for _, s in dated:
        for tag in sorted(set(s.get("tags") or [])):
            if tag and tag != FALLBACK_TAG:
                tag_counter[tag] += 1
    # 按 (-计数, 名称) 稳定排序：计数并列时不能依赖 Counter 的插入顺序，
    # 否则不同 PYTHONHASHSEED 下 set 迭代顺序会让产物字节漂移。
    top_tags = [t for t, _ in sorted(tag_counter.items(),
                                     key=lambda kv: (-kv[1], kv[0]))[:TOP_TAGS]]
    tag_daily: dict[str, Counter] = {t: Counter() for t in top_tags}
    for d, s in dated:
        if start <= d <= ref_day:
            for tag in sorted(set(s.get("tags") or [])):
                if tag in tag_daily:
                    tag_daily[tag][d] += 1
    tag_series = {}
    for tag in top_tags:
        run, vals = 0, []
        for d in days:
            run += tag_daily[tag].get(d, 0)
            vals.append(run)
        tag_series[tag] = vals

    # 逐日明细（倒序，窗口内），主要方向 = 当日新增站点 tags 的 Top2
    rows = []
    for d in reversed(days):
        added = [s for dd, s in dated if dd == d]
        if not added:
            continue
        c = Counter()
        for s in added:
            for t in sorted(set(s.get("tags") or [])):
                if t and t != FALLBACK_TAG:
                    c[t] += 1
        idx = days.index(d)
        rows.append({
            "date": d.isoformat(), "added": len(added), "cumulative": cumulative[idx],
            "top_tags": [t for t, _ in sorted(c.items(),
                                              key=lambda kv: (-kv[1], kv[0]))[:2]],
        })

    # 最近采纳日新站地图
    newest = [s for d, s in dated if d == ref_day]
    newest.sort(key=lambda s: (s.get("category") or "", (s.get("name") or "").lower()))
    today_sites = [{
        "name": s["name"], "url": s["url"], "description": s.get("description") or "",
        "category": s.get("category_name") or s.get("category") or "",
        "tags": list((s.get("tags") or []))[:3], "health": s.get("health"),
        "stars": (s.get("verified") or {}).get("stars"),
    } for s in newest]

    # 近 7 天收录质量回执（verify.json days 按日期聚合）
    vdays = verify.get("days") or {}
    funnel = []
    for i in range(FUNNEL_DAYS - 1, -1, -1):
        d = (ref_day - timedelta(days=i)).isoformat()
        rec = vdays.get(d) or {}
        funnel.append({
            "date": d, "checked": int(rec.get("checked") or 0),
            "pass": int(rec.get("pass") or 0), "review": int(rec.get("review") or 0),
            "fail": int(rec.get("fail") or 0), "added": int(rec.get("added") or 0),
        })

    evidence = verify.get("evidence") or {}
    totals = verify.get("totals") or {}
    stats = {
        "sites": len(sites), "dated": len(dated), "ref_day": ref_day.isoformat(),
        "window_start": start.isoformat(), "window_days": WINDOW_DAYS,
        "window_added": sum(daily_counts.values()), "base": base_count,
        "latest": cumulative[-1], "newest": len(newest), "tags": len(top_tags),
        "evidence": len(evidence) if isinstance(evidence, dict) else 0,
        "evidence_pass": sum(1 for x in evidence.values()
                             if isinstance(x, dict) and x.get("verdict") == "pass")
                       if isinstance(evidence, dict) else 0,
        "verify_added": int(totals.get("added") or 0) if isinstance(totals, dict) else 0,
    }
    return {
        "stats": stats, "days": [d.isoformat() for d in days],
        "daily": [daily_counts.get(d, 0) for d in days],
        "cumulative": cumulative, "tag_series": tag_series,
        "top_tags": top_tags, "rows": rows, "today_sites": today_sites,
        "funnel": funnel,
    }


# ---------------------------------------------------------------- SVG 曲线
def _svg_line(values: list[int], maximum: int, colour_var: str, *,
              width: int = 920, height: int = 250, left: int = 46,
              right: int = 16, top: int = 18, bottom: int = 34,
              cls: str = "") -> str:
    plot_w, plot_h = width - left - right, height - top - bottom
    n = len(values)
    max_y = max(1, maximum)
    pts = []
    for i, v in enumerate(values):
        x = left + (i * plot_w / (n - 1) if n > 1 else 0)
        y = top + plot_h - (v / max_y) * plot_h
        pts.append(f"{x:.1f},{y:.1f}")
    last_y = top + plot_h - (values[-1] / max_y) * plot_h
    return (f'<polyline class="{cls}" points="{" ".join(pts)}" fill="none" '
            f'stroke="var({colour_var})" stroke-width="2.2" '
            f'stroke-linejoin="round" stroke-linecap="round"/>'
            f'<circle cx="{left + plot_w:.1f}" cy="{last_y:.1f}" r="3.4" '
            f'fill="var({colour_var})"/>')


def render_growth_svg(series: dict) -> str:
    """累计曲线 + 每日新增柱（同一张图，双尺度）。"""
    days, daily, cum = series["days"], series["daily"], series["cumulative"]
    maximum = max(1, max(cum))
    max_daily = max(1, max(daily))
    width, height, left, right, top, bottom = 920, 250, 46, 16, 18, 34
    plot_w, plot_h = width - left - right, height - top - bottom
    parts = [f'<svg class="tl-svg" viewBox="0 0 {width} {height}" '
             'role="img" aria-label="近 30 天累计采纳曲线与每日新增">']
    # 横向网格 + 纵轴刻度（4 段）
    for i in range(5):
        y = top + plot_h * i / 4
        val = maximum - maximum * i / 4
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" '
                     'style="stroke:var(--border2)" stroke-width="1" stroke-dasharray="3 5"/>')
        parts.append(f'<text x="{left-8}" y="{y+4:.1f}" text-anchor="end" '
                     f'style="fill:var(--muted);font:10px var(--mono)">{val:.0f}</text>')
    # 每日新增柱（底部对齐，高度按当日最大值缩放）
    bar_w = plot_w / len(days) * 0.55
    for i, v in enumerate(daily):
        if not v:
            continue
        x = left + i * plot_w / len(days) - bar_w / 2
        h = (v / max_daily) * plot_h * 0.32
        parts.append(f'<rect x="{x:.1f}" y="{top+plot_h-h:.1f}" width="{bar_w:.1f}" '
                     f'height="{h:.1f}" style="fill:var(--accent2)" opacity=".34"/>')
    # 累计折线
    pts = []
    for i, v in enumerate(cum):
        x = left + (i * plot_w / (len(days) - 1) if len(days) > 1 else 0)
        y = top + plot_h - (v / maximum) * plot_h
        pts.append(f"{x:.1f},{y:.1f}")
    parts.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="var(--accent)" '
                 'stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>')
    # x 轴日期刻度（每 5 天 + 最后一天）
    for i, d in enumerate(days):
        if i % 5 and i != len(days) - 1:
            continue
        x = left + (i * plot_w / (len(days) - 1) if len(days) > 1 else 0)
        parts.append(f'<text x="{x:.1f}" y="{height-10}" text-anchor="middle" '
                     f'style="fill:var(--muted);font:10px var(--mono)">{d[5:]}</text>')
    parts.append('</svg>')
    return "".join(parts)


def render_tag_svg(series: dict) -> str:
    """Top 方向标签的 30 天累计折线（多线叠加）。"""
    days, tag_series = series["days"], series["tag_series"]
    maximum = max([1] + [v for vals in tag_series.values() for v in vals])
    width, height, left, right, top, bottom = 920, 250, 46, 16, 18, 34
    plot_w, plot_h = width - left - right, height - top - bottom
    parts = [f'<svg class="tl-svg" viewBox="0 0 {width} {height}" '
             'role="img" aria-label="近 30 天方向标签累计采纳曲线">']
    for i in range(5):
        y = top + plot_h * i / 4
        val = maximum - maximum * i / 4
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" '
                     'style="stroke:var(--border2)" stroke-width="1" stroke-dasharray="3 5"/>')
        parts.append(f'<text x="{left-8}" y="{y+4:.1f}" text-anchor="end" '
                     f'style="fill:var(--muted);font:10px var(--mono)">{val:.0f}</text>')
    for idx, (tag, values) in enumerate(tag_series.items()):
        colour = SERIES_VARS[idx % len(SERIES_VARS)]
        parts.append(_svg_line(values, maximum, colour, width=width, height=height,
                               left=left, right=right, top=top, bottom=bottom))
    for i, d in enumerate(days):
        if i % 5 and i != len(days) - 1:
            continue
        x = left + (i * plot_w / (len(days) - 1) if len(days) > 1 else 0)
        parts.append(f'<text x="{x:.1f}" y="{height-10}" text-anchor="middle" '
                     f'style="fill:var(--muted);font:10px var(--mono)">{d[5:]}</text>')
    parts.append('</svg>')
    return "".join(parts)


# ---------------------------------------------------------------- 页面渲染
def unified_nav(active: str = "/timeline/") -> tuple[str, str]:
    links = [('/', '首页'), ('/daily/', '每日速递'), ('/weekly/', '周报'), ('/rank/', '插件榜'),
             ('/data/', '开放数据'), ('/recipes/', '配方库'),
             ('/compare/', '对比矩阵'), ('/picker/', '选型罗盘'),
             ('/timeline/', '采纳时间线'), ('/coverage/', '版图缺口雷达'), ('/constellation/', 'AI 版图星图'), ('/uptime/', '可用性账本'), ('/posts/', '技术文章'), ('/models/', '模型雷达'),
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
 --online:#16a34a;--idle:#d97706;--down:#dc2626;--mono:ui-monospace,"SFMono-Regular",monospace;
 --glow-a:rgba(56,189,248,.20);--glow-b:rgba(167,139,250,.18);
 --shadow:0 4px 18px rgba(19,32,62,.055);
}
body.night{
 /* 设计稿 05 号板：VOID/SURFACE/EDGE/NEON-C/NEON-M/ONLINE/IDLE/TEXT */
 --bg:#05070b;--surface:rgba(11,18,27,.82);--solid:#0b121b;
 --border:rgba(18,48,63,.9);--border2:#12303f;
 --text:#e6f5ff;--soft:#b7c9df;--muted:#8ba0bd;
 --accent:#00e5ff;--accent2:#ff2ea6;--chip:rgba(0,229,255,.12);
 --online:#39ff88;--idle:#ffb020;--down:#ff5c5c;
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
.hero p{margin:0;color:var(--soft);font-size:15px;max-width:800px}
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
.tl-svg{display:block;width:100%;height:auto;overflow:visible}
.legend{display:flex;flex-wrap:wrap;gap:8px 18px;margin-top:12px}
.legend span{display:inline-flex;align-items:center;gap:6px;font-size:12px;color:var(--soft)}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;flex:none}
.legend b{font-weight:600;color:var(--muted)}
.tiles{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.tile{border:1px solid var(--border);border-radius:11px;background:var(--solid);padding:13px 14px;min-width:0}
.tile h3{margin:0 0 5px;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tile h3 a:hover{color:var(--accent)}
.tile p{margin:0 0 8px;font-size:11.5px;color:var(--soft);line-height:1.5;
 display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.chips{display:flex;flex-wrap:wrap;gap:5px}
.chips span{font-size:10.5px;border:1px solid var(--border2);border-radius:11px;
 padding:1px 7px;color:var(--muted)}
.chips .cat{color:var(--accent);border-color:var(--accent)}
.chips .ok{color:var(--online);border-color:var(--online)}
.chips .down{color:var(--down);border-color:var(--down)}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--border)}
th{font-weight:600;color:var(--muted);font-size:11px;letter-spacing:.03em}
td.num{text-align:right;font-family:var(--mono)}
tbody tr:hover{background:var(--chip)}
.tagpill{display:inline-block;margin-right:4px;padding:1px 7px;border-radius:10px;
 background:var(--chip);color:var(--accent);font-size:10.5px}
.foot{padding:30px 0 50px;color:var(--muted);font-size:12px;border-top:1px solid var(--border);margin-top:30px}
@media(max-width:720px){.stats{grid-template-columns:repeat(2,1fr)}
 .tiles{grid-template-columns:1fr}.hero{padding-top:38px}
 table{font-size:11px}th,td{padding:6px}}
/* ---- 设计稿 05 号板：采纳时间线赛博态（仅 body.night 生效，经典态零改动） ---- */
.dy-tl-design-only{display:none!important}
body.night .dy-tl-design-only{display:flex!important}
body.night::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:9999;
 background:repeating-linear-gradient(0deg,rgba(0,0,0,.12) 0 1px,transparent 1px 3px);opacity:.42}
body.night .top{top:28px;background:rgba(11,18,27,.9);border-bottom:1px solid #12303f}
body.night .top .brand,body.night .top .spacer{display:none}
body.night .top .brand.cm-u-brand{display:inline-flex!important}
body.night .btn{border-radius:2px;border-color:#12303f;background:rgba(11,18,27,.86);
 font-family:var(--mono);font-size:11px;letter-spacing:.05em}
body.night .btn:hover{color:var(--accent2);border-color:var(--accent2)}
body.night .wrap{max-width:1180px}
body.night .tag{border-radius:2px;font-family:var(--mono);font-size:10px;letter-spacing:.1em}
body.night .hero h1{font-family:"CM Orbitron",sans-serif;font-weight:900;
 font-size:clamp(30px,3.4vw,44px);letter-spacing:-.02em}
body.night .hero p{font-size:13px;color:var(--muted)}
body.night .stat,body.night section.panel,body.night .tile{border-radius:3px;border-color:#12303f}
body.night .stat b{font-family:"CM Orbitron",sans-serif;font-weight:900}
body.night .panel h2{font-family:"CM Chakra","Chakra Petch",sans-serif;font-weight:600}
body.night .note,body.night .legend,body.night td,body.night th{font-family:"CM Chakra","Chakra Petch",sans-serif}
body.night .chips span{border-radius:2px;font-family:var(--mono);font-size:10px}
body.night .tagpill{border-radius:2px;font-family:var(--mono)}
@media (prefers-reduced-motion:reduce){body.night::after{background:none}}
"""


def render_html(series: dict, warnings: list[str]) -> str:
    e = html.escape
    s = series["stats"]
    growth = render_growth_svg(series)
    tag_svg = render_tag_svg(series)
    legend = "".join(
        f'<span><i style="background:var({SERIES_VARS[i % len(SERIES_VARS)]})"></i>'
        f'{e(tag)} <b>{sum(series["tag_series"][tag])}</b></span>'
        for i, tag in enumerate(series["top_tags"]))
    tiles = []
    for site in series["today_sites"]:
        chips = [f'<span class="cat">{e(site["category"])}</span>']
        for t in site["tags"]:
            chips.append(f'<span>{e(t)}</span>')
        if site["health"] == "ok":
            chips.append('<span class="ok">在线</span>')
        elif site["health"] == "down":
            chips.append('<span class="down">失效</span>')
        if site["stars"]:
            chips.append(f'<span>★{int(site["stars"]):,}</span>')
        tiles.append(
            f'      <div class="tile"><h3><a href="{e(site["url"])}" target="_blank" '
            f'rel="noopener">{e(site["name"])}</a></h3><p>{e(site["description"])}</p>'
            f'<div class="chips">{"".join(chips)}</div></div>')
    if not tiles:
        tiles.append('<div class="tile"><p>最近采纳日暂无新站点。</p></div>')
    rows = []
    for r in series["rows"]:
        pills = "".join(f'<span class="tagpill">{e(t)}</span>' for t in r["top_tags"]) or "—"
        rows.append(
            f'        <tr><td>{e(r["date"])}</td><td class="num">{r["added"]}</td>'
            f'<td class="num">{r["cumulative"]}</td><td>{pills}</td></tr>')
    funnel = []
    for f in series["funnel"]:
        rate = f'{f["pass"] / f["checked"] * 100:.0f}%' if f["checked"] else "—"
        funnel.append(
            f'        <tr><td>{e(f["date"])}</td><td class="num">{f["checked"]}</td>'
            f'<td class="num">{f["pass"]}</td><td class="num">{f["review"]}</td>'
            f'<td class="num">{f["fail"]}</td><td class="num">{f["added"]}</td>'
            f'<td class="num">{rate}</td></tr>')
    warn_html = (f'<p class="note">数据降级提示：{e("；".join(warnings))}</p>'
                 if warnings else "")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>站点采纳时间线 · cyberMap</title>
<meta name="description" content="cyberMap 采纳时间线：近 30 天站点采纳增长曲线、方向标签趋势、最近采纳日新站地图与收录质量回执，全部由站内既有证据构建期聚合。">
<meta name="theme-color" content="#4f46e5">
<link rel="icon" href="/favicon.ico">
<link rel="canonical" href="{SITE_URL}/timeline/">
<style>@font-face{{font-family:"CM Orbitron";src:url("/fonts/cm-orbitron-latin.woff2") format("woff2");font-style:normal;font-weight:400 900;font-display:swap}}@font-face{{font-family:"CM Chakra";src:url("/fonts/cm-chakra-600-latin.woff2") format("woff2");font-style:normal;font-weight:600;font-display:swap}}@font-face{{font-family:"CM Mono";src:url("/fonts/cm-jetbrains-latin.woff2") format("woff2");font-style:normal;font-weight:400 700;font-display:swap}}</style>
<script>try{{if(document.cookie.split('; ').indexOf('night=1')>=0)document.documentElement.classList.add('night')}}catch(e){{}}</script>
<style>{PAGE_CSS}</style><link rel="stylesheet" href="/css/cm-unified-header.css"><script src="/js/cm-unified-header.js"></script>
</head>
<body>
<div class="cm-hudbar cm-design-only dy-tl-design-only cm-u-hud cm-u-only" id="dyTlHud"><span class="cm-hudbar-dot" aria-hidden="true"></span><span class="cm-hudbar-status">SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.11</span><span class="cm-hudbar-metrics">LAT 27.4ms · SECTION 08 // ADOPTION TIMELINE · {s['dated']} ADOPTED · {s['evidence']} EVIDENCE · {s['tags']} VECTORS</span><span class="cm-hudbar-clock">--:--:--</span><span class="cm-hudbar-tz">UTC+8</span></div>
<header class="top navbar user-info-navbar cm-u-nav">
  <div class="brand">cyberMap / timeline</div>
  {UNIFIED_BRAND}
  {UNIFIED_LINKS}
  <div class="spacer"></div>
  <span class="cm-u-util">
  <a class="btn" href="/daily/">看每日速递</a>
  <button class="btn" id="themeBtn" type="button">切换主题</button>
  </span>
</header>
<div class="wrap">
  <section class="hero">
    <div class="tag">Adoption timeline · 30 天增长视图 · 随每日收录自动重建</div>
    <h1>站点采纳时间线</h1>
    <p>每日速递按天列出「今天收了什么」，这条时间线回答「最近在往哪些方向长」。把 {s['dated']} 条带采纳日期的站点与 {s['evidence']} 条验证证据按日聚合：累计曲线看整体增速，方向曲线看重点赛道，最近采纳日地图看最新一批，质量回执看收录门槛。全部在构建期算好，前端零请求。</p>
  </section>
{warn_html}
  <section class="stats">
    <div class="stat"><b>{s['dated']}</b><span>带日期的采纳站点</span></div>
    <div class="stat"><b>{s['window_added']}</b><span>近 30 天新增</span></div>
    <div class="stat"><b>{s['tags']}</b><span>追踪方向标签</span></div>
    <div class="stat"><b>{s['newest']}</b><span>{e(s['ref_day'])} 新站</span></div>
  </section>
  <section class="panel" id="tl-growth">
    <h2>累计采纳曲线</h2>
    <p class="note">近 {s['window_days']} 天（{e(s['window_start'])} → {e(s['ref_day'])}）；折线为累计站点数，柱为当日新增。窗口起点前已有 {s['base']} 条计入基数。</p>
    {growth}
  </section>
  <section class="panel" id="tl-tags">
    <h2>方向标签采纳趋势</h2>
    <p class="note">按方向标签统计的累计采纳数；「AI 应用」为兜底标签不计入方向曲线。曲线按构建期数据生成，不额外探测。</p>
    {tag_svg}
    <div class="legend">{legend}</div>
  </section>
  <section class="panel" id="tl-today">
    <h2>{e(s['ref_day'])} 新站地图</h2>
    <p class="note">最近采纳日入库的站点，分类、标签、健康态与 stars 均取自站内既有验证证据。</p>
    <div class="tiles">
{chr(10).join(tiles)}
    </div>
  </section>
  <section class="panel" id="tl-log">
    <h2>采纳节奏</h2>
    <p class="note">近 30 天逐日新增、累计与当日主要方向（取 tags 前两位）。</p>
    <table><thead><tr><th>日期</th><th style="text-align:right">新增</th><th style="text-align:right">累计</th><th>主要方向</th></tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody></table>
  </section>
  <section class="panel" id="tl-funnel">
    <h2>收录质量回执（近 7 天）</h2>
    <p class="note">来自 /daily/verify.json 的当日漏斗：候选实探数、pass / review / fail 判定与实际收录数。</p>
    <table><thead><tr><th>日期</th><th style="text-align:right">实探</th><th style="text-align:right">pass</th><th style="text-align:right">review</th><th style="text-align:right">fail</th><th style="text-align:right">收录</th><th style="text-align:right">通过率</th></tr></thead>
<tbody>
{chr(10).join(funnel)}
</tbody></table>
  </section>
  <section class="foot">
    时间线只做站内既有证据的聚合，不新增网络请求、不改写任何数据源；与周报（按周文字回顾）、对比矩阵（同类横排）、选型罗盘（单次决策）各自独立。想看逐日站点详情请前往每日速递，想看机器可读全量数据请前往开放数据层。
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
def validate(series: dict, html_text: str) -> list[str]:
    markers = ("ADOPTION TIMELINE", "站点采纳时间线", "累计采纳曲线",
               "方向标签采纳趋势", "收录质量回执")
    for marker in markers:
        if marker not in html_text:
            raise ValueError(f"index.html 缺少关键内容：{marker}")
    for anchor in ("tl-growth", "tl-tags", "tl-today", "tl-log", "tl-funnel"):
        if f'id="{anchor}"' not in html_text:
            raise ValueError(f"index.html 缺少锚点 {anchor}")
    if html_text.count('<svg class="tl-svg"') != 2:
        raise ValueError("index.html 应含累计曲线与方向曲线两张 SVG")
    if not series["rows"]:
        raise ValueError("采纳节奏为空")
    return [f"schema={SCHEMA}", f"dated={series['stats']['dated']}",
            f"window_added={series['stats']['window_added']}",
            f"tags={series['stats']['tags']}", f"newest={series['stats']['newest']}"]


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 cyberMap /timeline/ 站点采纳时间线")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1],
                    help="cyberMap 仓库根目录")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args()

    repo = args.repo.resolve()
    try:
        payload, warnings = collect_sites(repo)
        verify, verify_warn = load_verify(repo)
        warnings = list(warnings) + verify_warn
        series = build_series(payload["sites"], verify)
        html_text = render_html(series, warnings)
        checks = validate(series, html_text)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1

    result = {"ok": True, "stats": series["stats"], "checks": checks,
              "warnings": warnings, "outputs": [str(OUT_REL)],
              "newest": [s["name"] for s in series["today_sites"]]}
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
