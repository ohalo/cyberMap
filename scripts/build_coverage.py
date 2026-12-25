#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cyberMap · 版图缺口雷达生成器（/coverage/）

回答一个其它页面都不回答的问题：**导航站哪些方向该补了**。
从 17 个常设分类统计条目数 / 近 30 天新增 / 最近收录距今 / 验证覆盖率 /
健康态分布，识别长期零新增、条目稀薄、证据稀薄、健康退化的「饥饿分类」，
并用全站 Top 方向标签与本分类标签分布的差集给出下一轮收录方向建议。

与采纳时间线（时间曲线）、对比矩阵（同类横排）、开放数据层（全量目录）、
选型罗盘（单次决策）正交：这里只做「结构诊断 + 缺口建议」。

设计约束（与 build_timeline.py / build_picker.py 同口径）
------------------------------------------------------
* 零新增依赖、零新增网络探测：只读 webstack.yml（经 build_data.collect）；
  矩阵、热力图与建议全部在构建期算好，前端零请求。
* 只读数据源：绝不改写 webstack.yml 及任何 daily/data 产物。
* 幂等：基准日取站内最新收录日（不用 date.today），不写生成时间戳；
  所有 set 迭代显式 sorted，不同 PYTHONHASHSEED 下字节一致；原子写入；
  --check 只校验不写文件。
* 方向建议只引用站内已有标签与条目计数，明确标注「非新发现项目」，
  绝不臆造外部渠道或未经核验的候选。
* 赛博态遵循设计稿 05 号板（仅 body.night 生效，经典态零改动），
  顶栏接 /css/cm-unified-header.css 的 cm-u-* 契约。
* 靠 _config.yml 的 ``skip_render: coverage/**`` 原样发布，不改主题。

由用户级 skill `cybermap-daily` 的 add 在每日收录成功后自动调用（置于
build_timeline 之后）；也可手动：

    python scripts/build_coverage.py --repo <repo>
    python scripts/build_coverage.py --repo <repo> --check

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
OUT_REL = Path("source/coverage/index.html")
SCHEMA = 1
WINDOW_DAYS = 30
STALE_DAYS = 21          # 近 30 天零新增 且 最近收录距今 >= 21 天（或从未有日期尾注）→ 沉寂
THIN_COUNT = 5           # 条目数 <= 5 → 稀薄
LOW_VERIFY = 0.3         # 验证覆盖率 < 30% → 证据待补（质量维度，不单独判定饥饿）
DOWN_MIN = 2             # down 至少 2 条且占比 >= 30% → 健康退化
DOWN_RATIO = 0.3
TOP_TAGS = 8             # 方向空白热力图取全站 Top 8 标签
SUGGEST_TAGS = 3         # 每个饥饿分类最多给 3 条方向建议
FALLBACK_TAG = "AI 应用"  # infer_tags 兜底标签，不代表真实方向
SELF_CATEGORIES = {"myBlog"}  # 站点自留页，不产出「补站点」方向建议
STATUS_REL = Path.home() / ".workbuddy/skills/cybermap-daily/state/reports/daily-status.json"

CM_HEX = ('<svg viewBox="0 0 32 32" aria-hidden="true">'
          '<path d="M16 2 28 9v14l-12 7L4 23V9z" fill="none" stroke="currentColor" stroke-width="2"/>'
          '<path d="M16 8 23 12v8l-7 4-7-4v-8z" fill="currentColor" opacity=".25"/></svg>')


# ---------------------------------------------------------------- 数据准备
def parse_day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def priority_receipt(ref_day: date) -> dict:
    """读取当日执行状态里的「候选优先级回执」（只读、可选、零新增探测）。

    方案②的诚实度量：verify 阶段标注 pass 候选中 suggested.category 命中当前
    饥饿分类的条目，add 阶段记录其中实际收录数。按 ref_day 匹配日期而不是
    date.today()，保证不同日期重跑同一份数据字节一致；状态文件缺失时优雅降级。
    """
    default = {"available": False, "candidates": 0, "added": 0,
               "candidate_names": [], "added_names": []}
    try:
        data = json.loads(STATUS_REL.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default
    if data.get("date") != ref_day.isoformat():
        return default
    return {
        "available": True,
        "candidates": int(data.get("hungry_priority_candidates", 0) or 0),
        "added": int(data.get("hungry_priority_added", 0) or 0),
        "candidate_names": list(data.get("hungry_priority_candidate_names") or []),
        "added_names": list(data.get("hungry_priority_added_names") or []),
    }


def build_matrix(payload: dict) -> dict:
    """按分类计算覆盖指标；基准日 = 站内最新收录日，保证幂等。"""
    sites = payload["sites"]
    categories = payload["categories"]
    dated = [(parse_day(s.get("date")), s) for s in sites]
    dated = [(d, s) for d, s in dated if d is not None]
    if not dated:
        raise ValueError("站内没有带采纳日期的条目，无法计算收录新鲜度")
    ref_day = max(d for d, _ in dated)
    window_start = ref_day - timedelta(days=WINDOW_DAYS - 1)

    by_cat: dict[str, list[dict]] = {}
    global_tags: Counter = Counter()
    for s in sites:
        by_cat.setdefault(s["category"], []).append(s)
        for t in sorted(set(s.get("tags") or [])):
            if t and t != FALLBACK_TAG:
                global_tags[t] += 1
    # 稳定排序：(-计数, 名称)，并列时不能依赖 Counter 插入顺序
    top_tags = [t for t, _ in sorted(global_tags.items(),
                                     key=lambda kv: (-kv[1], kv[0]))[:TOP_TAGS]]

    rows: list[dict] = []
    for cat in categories:
        key = cat["key"]
        items = by_cat.get(key, [])
        dates = [d for d in (parse_day(s.get("date")) for s in items) if d is not None]
        recent = sum(1 for d in dates if window_start <= d <= ref_day)
        last = max(dates) if dates else None
        days_since = (ref_day - last).days if last else None
        verified = sum(1 for s in items if s.get("verified") is not None)
        health = Counter(s.get("health") or "unknown" for s in items)
        total = len(items)
        coverage = verified / total if total else 0.0

        cat_tags: Counter = Counter()
        for s in items:
            for t in sorted(set(s.get("tags") or [])):
                if t and t != FALLBACK_TAG:
                    cat_tags[t] += 1
        tag_counts = [cat_tags.get(t, 0) for t in top_tags]

        # 缺口标记决定「饥饿」= 该补站点；证据覆盖是独立质量维度，不能把
        # 19~23 条但老条目无证据的健康分类误判成缺口（12-05 实测修正）。
        flags, score = [], 0
        if recent == 0 and (days_since is None or days_since >= STALE_DAYS):
            flags.append("沉寂")
            score += 3
        if total <= THIN_COUNT:
            flags.append("稀薄")
            score += 2
        if health.get("down", 0) >= DOWN_MIN and health["down"] / total >= DOWN_RATIO:
            flags.append("健康退化")
            score += 2
        if recent == 0:
            score += 1
        level = "hungry" if flags else ("watch" if recent <= 1 else "healthy")
        # 证据待补：单独统计，不参与饥饿判定，不夸大「缺站点」的含义。
        evidence_gap = bool(total and coverage < LOW_VERIFY)

        # 方向建议：全站 Top 标签中本分类计数最低的（优先 0 条 = 完全空白）。
        # 只引用站内既有标签与计数，不臆造新项目；自留分类不产出补站建议。
        if flags and key not in SELF_CATEGORIES:
            ranked = sorted(((cat_tags.get(t, 0), t) for t in top_tags),
                            key=lambda kv: (kv[0], kv[1]))
            gaps = [{"tag": t, "here": n, "all": global_tags[t]}
                    for n, t in ranked[:SUGGEST_TAGS]]
        else:
            gaps = []

        rows.append({
            "key": key, "name": cat["name"], "group": cat["group"],
            "count": total, "recent": recent,
            "last": last.isoformat() if last else None, "days_since": days_since,
            "verified": verified, "coverage": coverage,
            "health_ok": health.get("ok", 0), "health_down": health.get("down", 0),
            "health_unverified": health.get("unverified", 0),
            "health_unknown": health.get("unknown", 0),
            "flags": flags, "level": level, "score": score,
            "evidence_gap": evidence_gap,
            "tag_counts": tag_counts, "gaps": gaps,
        })

    # 稳定排序：饥饿优先 → score 高优先 → 条目少优先 → key 升序
    rows.sort(key=lambda r: (r["level"] != "hungry", -r["score"],
                             r["count"], r["key"]))
    hungry = [r for r in rows if r["level"] == "hungry"]
    watch = [r for r in rows if r["level"] == "watch"]
    # 今日命中饥饿分类数（2026-12-23 上线）：以基准日 ref_day（站内最新收录日）
    # 为「今日」，统计当日新增条目中落入当前饥饿分类的数量与分类名。
    # 用 ref_day 而非 date.today() 保证幂等；只搬运站内既有日期与分类，零新增探测。
    hungry_keys = {r["key"] for r in hungry}
    today_sites = [s for s in sites if parse_day(s.get("date")) == ref_day]
    today_hits = [s for s in today_sites if s["category"] in hungry_keys]
    today_hit_cats = sorted({s["category"] for s in today_hits})
    priority = priority_receipt(ref_day)

    stats = {
        "categories": len(categories), "sites": len(sites),
        "ref_day": ref_day.isoformat(), "window_start": window_start.isoformat(),
        "window_days": WINDOW_DAYS, "hungry": len(hungry), "watch": len(watch),
        "stale": sum(1 for r in rows if "沉寂" in r["flags"]),
        "evidence_gap": sum(1 for r in rows if r["evidence_gap"]),
        "coverage_all": (sum(r["verified"] for r in rows) / len(sites)) if sites else 0.0,
        "down_all": sum(r["health_down"] for r in rows),
        "tags": len(top_tags),
        "today_date": ref_day.isoformat(), "today_added": len(today_sites),
        "today_hungry_hits": len(today_hits),
        "today_hungry_categories": today_hit_cats,
        "priority_candidates": priority["candidates"],
        "priority_added": priority["added"],
    }
    return {"stats": stats, "rows": rows, "top_tags": top_tags,
            "hungry": hungry, "watch": watch, "priority": priority}


# ---------------------------------------------------------------- 页面渲染
def unified_nav(active: str = "/coverage/") -> tuple[str, str]:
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
.tablewrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--border);white-space:nowrap}
th{font-weight:600;color:var(--muted);font-size:11px;letter-spacing:.03em}
td.num{text-align:right;font-family:var(--mono)}
tbody tr:hover{background:var(--chip)}
tr.hungry{background:rgba(255,46,166,.055)}
.cat-name{font-weight:600}
.group-name{font-size:10.5px;color:var(--muted)}
.badge{display:inline-block;padding:1px 7px;border-radius:10px;border:1px solid var(--border2);
 font-size:10.5px;color:var(--muted)}
.badge.warn{color:var(--idle);border-color:var(--idle)}
.badge.bad{color:var(--down);border-color:var(--down)}
.bar{display:inline-block;vertical-align:middle;width:52px;height:6px;border-radius:3px;
 background:var(--chip);overflow:hidden;margin-left:6px}
.bar i{display:block;height:100%;background:var(--accent)}
.bar.recent i{background:var(--accent2)}
.heat{width:100%;border-collapse:separate;border-spacing:3px}
.heat td,.heat th{border:0;padding:0;text-align:center;font-size:10.5px;white-space:normal}
.heat th{color:var(--muted);font-size:10px;vertical-align:bottom;max-width:74px}
.heat .hcell{border-radius:3px;padding:5px 2px;font-family:var(--mono);font-size:10.5px}
.heat .zero{background:var(--chip);color:var(--muted)}
.heat .one{background:rgba(6,182,212,.16);color:var(--accent2)}
.heat .few{background:rgba(79,70,229,.22);color:var(--accent)}
.heat .many{background:rgba(255,46,166,.20);color:var(--accent2)}
.tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.tile{border:1px solid var(--border);border-radius:11px;background:var(--solid);padding:13px 15px;min-width:0}
.tile.hungry{border-color:var(--accent2)}
.tile h3{margin:0 0 5px;font-size:14px}
.tile p{margin:0 0 8px;font-size:11.5px;color:var(--soft);line-height:1.5}
.chips{display:flex;flex-wrap:wrap;gap:5px}
.chips span{font-size:10.5px;border:1px solid var(--border2);border-radius:11px;
 padding:1px 7px;color:var(--muted)}
.chips .cat{color:var(--accent);border-color:var(--accent)}
.chips .bad{color:var(--down);border-color:var(--down)}
.chips .warn{color:var(--idle);border-color:var(--idle)}
.gaps{margin:6px 0 0;padding-left:16px;font-size:11.5px;color:var(--soft)}
.gaps li{margin:2px 0}
.foot{padding:30px 0 50px;color:var(--muted);font-size:12px;border-top:1px solid var(--border);margin-top:30px}
@media(max-width:720px){.stats{grid-template-columns:repeat(2,1fr)}
 .tiles{grid-template-columns:1fr}.hero{padding-top:38px}
 table{font-size:11px}th,td{padding:6px}}
/* ---- 设计稿 05 号板：版图缺口雷达赛博态（仅 body.night 生效，经典态零改动） ---- */
.dy-cv-design-only{display:none!important}
body.night .dy-cv-design-only{display:flex!important}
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
body.night .note,body.night td,body.night th{font-family:"CM Chakra","Chakra Petch",sans-serif}
body.night .badge,body.night .chips span{border-radius:2px;font-family:var(--mono);font-size:10px}
body.night .hcell{border-radius:1px}
@media (prefers-reduced-motion:reduce){body.night::after{background:none}}
"""


def render_html(series: dict, warnings: list[str]) -> str:
    e = html.escape
    s, rows = series["stats"], series["rows"]
    top_tags = series["top_tags"]
    max_count = max([r["count"] for r in rows] + [1])

    # 分类矩阵
    matrix = []
    for r in rows:
        flags = "".join(f'<span class="badge {"bad" if f in ("沉寂", "健康退化") else "warn"}">{e(f)}</span>'
                        for f in r["flags"]) or '<span class="badge">正常</span>'
        if r["evidence_gap"]:
            flags += '<span class="badge">证据待补</span>'
        health = (f'<span style="color:var(--online)">{r["health_ok"]}</span> / '
                  f'<span style="color:var(--down)">{r["health_down"]}</span> / '
                  f'<span style="color:var(--idle)">{r["health_unverified"]}</span> / '
                  f'<span style="color:var(--muted)">{r["health_unknown"]}</span>')
        days = r["days_since"] if r["days_since"] is not None else "—"
        matrix.append(
            f'        <tr class="{r["level"]}"><td><span class="cat-name">{e(r["name"])}</span>'
            f'<br><span class="group-name">{e(r["group"])} · <code>{e(r["key"])}</code></span></td>'
            f'<td class="num">{r["count"]}<span class="bar"><i style="width:{r["count"]/max_count*100:.0f}%"></i></span></td>'
            f'<td class="num">{r["recent"]}<span class="bar recent"><i style="width:{r["recent"]/max_count*100:.0f}%"></i></span></td>'
            f'<td class="num">{e(r["last"] or "—")}<br><span class="group-name">{days} 天前</span></td>'
            f'<td class="num">{r["coverage"]*100:.0f}%<br><span class="group-name">{r["verified"]}/{r["count"]}</span></td>'
            f'<td class="num">{health}</td><td>{flags}</td></tr>')
    if not matrix:
        matrix.append('        <tr><td colspan="7">暂无分类数据。</td></tr>')

    # 方向空白热力图（构建期算好；0 = 本分类完全空白）
    head = "".join(f'<th>{e(t)}<br><span class="group-name">全站 {series["global_tags"][t]}</span></th>'
                   for t in top_tags)
    heat_rows = []
    for r in rows:
        cells = []
        for n in r["tag_counts"]:
            cls = "zero" if n == 0 else ("one" if n == 1 else ("few" if n <= 3 else "many"))
            cells.append(f'<td class="hcell {cls}" title="{e(r["name"])} · {n} 条">{n}</td>')
        heat_rows.append(f'        <tr><th style="text-align:left">{e(r["name"])}</th>{"".join(cells)}</tr>')

    # 饥饿分类卡片 + 方向建议
    tiles = []
    for r in series["hungry"]:
        chips = []
        for f in r["flags"]:
            cls = "bad" if f in ("沉寂", "健康退化") else "warn"
            chips.append(f'<span class="{cls}">{e(f)}</span>')
        chips.append(f'<span class="cat">{r["count"]} 条</span>')
        chips.append(f'<span>近 {s["window_days"]} 天 +{r["recent"]}</span>')
        chips.append(f'<span>验证 {r["coverage"]*100:.0f}%</span>')
        gap_items = []
        for g in r["gaps"]:
            state = "完全空白" if g["here"] == 0 else "仅 " + str(g["here"]) + " 条"
            gap_items.append(
                f'<li><b>{e(g["tag"])}</b>：站内共 {g["all"]} 条，本分类{state}</li>')
        gaps = "".join(gap_items)
        if not gaps:
            gaps = '<li>站点自留分类，不产出补站建议。</li>'
        ago = "（{} 天前）".format(r["days_since"]) if r["days_since"] is not None else ""
        tiles.append(
            f'      <div class="tile hungry"><h3>{e(r["name"])} <span class="group-name">{e(r["key"])}</span></h3>'
            f'<p>{e(r["group"])} · 最近收录 {e(r["last"] or "—")}{ago}'
            f'，健康 ok/down/未验/未检 = {r["health_ok"]}/{r["health_down"]}/{r["health_unverified"]}/{r["health_unknown"]}。</p>'
            f'<div class="chips">{"".join(chips)}</div>'
            f'<ul class="gaps">{gaps}</ul></div>')
    if not tiles:
        tiles.append('<div class="tile"><h3>暂无饥饿分类</h3><p>17 个常设分类近 30 天都有新增且证据覆盖达标。</p></div>')

    watch_names = "、".join(e(r["name"]) for r in series["watch"]) or "无"
    hit_names = "、".join(e(n) for n in s["today_hungry_categories"]) or "无"
    pr = series["priority"]
    if pr["available"]:
        pr_cands = "、".join(e(n) for n in pr["candidate_names"]) or "无"
        pr_added = "、".join(e(n) for n in pr["added_names"]) or "无"
        pr_text = (f'候选优先级回执：当日 pass 候选中 suggested.category 命中当前饥饿分类 '
                   f'<b>{pr["candidates"]}</b> 条（{pr_cands}），实际收录 <b>{pr["added"]}</b> 条'
                   f'（{pr_added}）；仅在同等合格条件下优先，不降低 verify pass 标准。')
    else:
        pr_text = "候选优先级回执：暂无当日 verify 报告，不对未见证据作断言。"
    today_hit_html = (
        f'    <p class="note" id="cv-today-hits">今日回喂回执（{e(s["today_date"])}）：'
        f'当日新增 {s["today_added"]} 条，命中饥饿分类 <b>{s["today_hungry_hits"]}</b> 条'
        f'（{hit_names}）。发现阶段按饥饿分类形态与方向标签双加权检索，命中候选仍须逐条 verify pass。</p>\n'
        f'    <p class="note" id="cv-priority-hits">{pr_text}</p>')
    warn_html = (f'<p class="note">数据降级提示：{e("；".join(warnings))}</p>'
                 if warnings else "")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>版图缺口雷达 · cyberMap</title>
<meta name="description" content="cyberMap 版图缺口雷达：17 个常设分类的条目数、近 30 天新增、最近收录距今、验证覆盖率与健康态分布，识别饥饿分类并给出下一轮收录方向建议。">
<meta name="theme-color" content="#4f46e5">
<link rel="icon" href="/favicon.ico">
<link rel="canonical" href="{SITE_URL}/coverage/">
<style>@font-face{{font-family:"CM Orbitron";src:url("/fonts/cm-orbitron-latin.woff2") format("woff2");font-style:normal;font-weight:400 900;font-display:swap}}@font-face{{font-family:"CM Chakra";src:url("/fonts/cm-chakra-600-latin.woff2") format("woff2");font-style:normal;font-weight:600;font-display:swap}}@font-face{{font-family:"CM Mono";src:url("/fonts/cm-jetbrains-latin.woff2") format("woff2");font-style:normal;font-weight:400 700;font-display:swap}}</style>
<script>try{{if(document.cookie.split('; ').indexOf('night=1')>=0)document.documentElement.classList.add('night')}}catch(e){{}}</script>
<style>{PAGE_CSS}</style><link rel="stylesheet" href="/css/cm-unified-header.css"><script src="/js/cm-unified-header.js"></script>
</head>
<body>
<div class="cm-hudbar cm-design-only dy-cv-design-only cm-u-hud cm-u-only" id="dyCvHud"><span class="cm-hudbar-dot" aria-hidden="true"></span><span class="cm-hudbar-status">SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.12</span><span class="cm-hudbar-metrics">LAT 27.4ms · SECTION 09 // COVERAGE RADAR · {s['categories']} SECTORS · {s['hungry']} STARVING · {s['coverage_all']*100:.0f}% VERIFIED · {s['down_all']} DOWN · TODAY HITS {s['today_hungry_hits']}</span><span class="cm-hudbar-clock">--:--:--</span><span class="cm-hudbar-tz">UTC+8</span></div>
<header class="top navbar user-info-navbar cm-u-nav">
  <div class="brand">cyberMap / coverage</div>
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
    <div class="tag">Coverage radar · 17 分类结构诊断 · 随每日收录自动重建</div>
    <h1>版图缺口雷达</h1>
    <p>每日速递回答「今天收了什么」，采纳时间线回答「最近在往哪长」，这张雷达回答「哪些方向该补了」。以站内最新收录日 {e(s['ref_day'])} 为基准，对 {s['categories']} 个常设分类统计条目规模、近 {s['window_days']} 天新增、最近收录距今、验证覆盖率与健康态分布，把长期零新增、条目稀薄、证据稀薄或健康退化的分类标为饥饿，并用全站方向标签与本分类的差值给出补强建议。全部构建期算好，前端零请求、零新增探测。</p>
  </section>
{warn_html}
  <section class="stats">
    <div class="stat"><b>{s['categories']}</b><span>常设分类</span></div>
    <div class="stat"><b>{s['hungry']}</b><span>饥饿分类</span></div>
    <div class="stat"><b>{s['stale']}</b><span>长期沉寂</span></div>
    <div class="stat"><b>{s['coverage_all']*100:.0f}%</b><span>全站验证覆盖率</span></div>
  </section>
  <section class="panel" id="cv-matrix">
    <h2>分类覆盖矩阵</h2>
    <p class="note">条形为相对条目数（蓝）与近 {s['window_days']} 天新增（青）；健康态列依次为 在线 / 失效 / 无法验证 / 未检。基准日 {e(s['ref_day'])}，窗口 {e(s['window_start'])} → {e(s['ref_day'])}。</p>
    <div class="tablewrap"><table><thead><tr><th>分类</th><th style="text-align:right">条目数</th><th style="text-align:right">近 {s['window_days']} 天新增</th><th style="text-align:right">最近收录</th><th style="text-align:right">验证覆盖</th><th style="text-align:right">健康 ok/down/未验/未检</th><th>标记</th></tr></thead>
<tbody>
{chr(10).join(matrix)}
</tbody></table></div>
  </section>
  <section class="panel" id="cv-hungry">
    <h2>饥饿分类与下一轮方向建议</h2>
{today_hit_html}
    <p class="note">沉寂 = 近 {s['window_days']} 天零新增且最近收录距今 ≥ {STALE_DAYS} 天（含从未按新流程标注日期的老分类）；稀薄 = 条目 ≤ {THIN_COUNT}；健康退化 = 失效 ≥ {DOWN_MIN} 条且占比 ≥ {DOWN_RATIO*100:.0f}%。「证据待补」（验证覆盖率 &lt; {LOW_VERIFY*100:.0f}%，本轮 {s['evidence_gap']} 个）是独立质量维度，<b>不单独判定该补站点</b>——老条目没有验证证据不等于方向该放弃。方向建议只对比站内已有标签分布，<b>不是新发现或已验证的项目</b>，实际收录仍须逐条走 verify。观察名单：{watch_names}。</p>
    <div class="tiles">
{chr(10).join(tiles)}
    </div>
  </section>
  <section class="panel" id="cv-tags">
    <h2>方向空白热力图</h2>
    <p class="note">行是分类，列是全站 Top {s['tags']} 方向标签（已排除兜底「{FALLBACK_TAG}」）。数字为该分类下带此标签的条目数，<code>0</code> 表示本方向在站内已有但在该分类完全空白。标签与计数均来自站内既有索引。</p>
    <div class="tablewrap"><table class="heat"><thead><tr><th>分类 / 方向</th>{head}</tr></thead>
<tbody>
{chr(10).join(heat_rows)}
</tbody></table></div>
  </section>
  <section class="panel" id="cv-method">
    <h2>口径与边界</h2>
    <p class="note">所有指标只看站内既有数据：分类与条目来自 webstack.yml，日期来自新增条目自动追加的「· YYYY-MM-DD 收录」尾注，验证证据来自 verify.json，健康态来自 health.json，方向标签来自 build_daily 的 infer_tags。没有证据的条目按未验证计，不伪造发现渠道或外部推荐。饥饿标记是结构诊断，不等于该分类没有价值；相邻观察名单表示已有新增但节奏偏慢。想看逐日明细请前往采纳时间线，想看全量目录请前往开放数据层。</p>
  </section>
  <section class="foot">
    版图缺口雷达只做站内既有证据的聚合与差值计算，不新增网络请求、不改写任何数据源；与采纳时间线（时间曲线）、对比矩阵（同类横排）、选型罗盘（单次决策）各自独立。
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
    markers = ("COVERAGE RADAR", "版图缺口雷达", "分类覆盖矩阵",
               "饥饿分类与下一轮方向建议", "今日回喂回执", "候选优先级回执",
               "方向空白热力图", "口径与边界")
    for marker in markers:
        if marker not in html_text:
            raise ValueError(f"index.html 缺少关键内容：{marker}")
    for anchor in ("cv-matrix", "cv-hungry", "cv-today-hits", "cv-priority-hits",
                   "cv-tags", "cv-method"):
        if f'id="{anchor}"' not in html_text:
            raise ValueError(f"index.html 缺少锚点 {anchor}")
    if html_text.count('<tr class="hungry">') != len(series["hungry"]):
        raise ValueError("饥饿分类卡片数与统计不一致")
    if not series["rows"]:
        raise ValueError("分类矩阵为空")
    return [f"schema={SCHEMA}", f"categories={series['stats']['categories']}",
            f"hungry={series['stats']['hungry']}",
            f"stale={series['stats']['stale']}",
            f"tags={series['stats']['tags']}",
            f"today_hits={series['stats']['today_hungry_hits']}",
            f"priority={series['stats']['priority_candidates']}/{series['stats']['priority_added']}"]


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 cyberMap /coverage/ 版图缺口雷达")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1],
                    help="cyberMap 仓库根目录")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args()

    repo = args.repo.resolve()
    try:
        payload, warnings = collect_sites(repo)
        series = build_matrix(payload)
        series["global_tags"] = {t: sum(1 for s in payload["sites"]
                                        if t in (s.get("tags") or [])) for t in series["top_tags"]}
        html_text = render_html(series, warnings)
        checks = validate(series, html_text)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1

    result = {"ok": True, "stats": series["stats"], "checks": checks,
              "warnings": warnings, "outputs": [str(OUT_REL)],
              "hungry": [r["name"] for r in series["hungry"]],
              "watch": [r["name"] for r in series["watch"]]}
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
