#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cyberMap · 站点可用性账本生成器（/uptime/）

把每周 health_check.py 产出的 ``source/daily/health.json`` 快照累积为轻量历史
（skill state 下的 health-history.json），构建期生成静态页面：近 N 次周检的
三态趋势条 + 长期异常观察名单 + 逐站热力带 + 口径说明。

与其它产物正交：health.json 只回答「当前三态」，freshness 回答「上游是否活跃」，
stars-history 回答「涨星趋势」；这里只回答「长期看谁一直不稳」。

设计约束
--------
* 零新增依赖、零新增网络探测：只读 health.json + state 历史，绝不发请求；
  新快照按 generated_at 去重，health 的 7 天降频天然成为账本的采样节奏。
* 只读仓库数据：绝不改写 webstack.yml / health.json 及其它产物；历史文件只写
  skill state（不随站点发布）。
* 幂等：页面不写生成时间戳，基准日取最新快照日期；所有 set / dict 迭代显式
  sorted，PYTHONHASHSEED 漂移下字节一致；原子写入；--check 只校验不写。
* 判定纪律：unverified 是本机网络不可判定，**绝不判失效**；样本 < 2 次时不下
  长期结论，只展示原始计数；观察名单是人工复核线索，不是自动下架依据。
* 赛博态遵循设计稿 05 号板（仅 body.night 生效，经典态零改动），
  顶栏接 /css/cm-unified-header.css 契约，SECTION 11 HUD。
* 靠 _config.yml 的 ``skip_render: uptime/**`` 原样发布，不改主题。

由用户级 skill `cybermap-daily` 的 add 在每日收录成功后自动调用（置于
build_constellation 之后，第 15 步）；也可手动：

    python scripts/build_uptime.py --repo <repo>
    python scripts/build_uptime.py --repo <repo> --check
    python scripts/build_uptime.py --repo <repo> --state-dir <dir>

退出码：0 成功；1 数据/参数/写入错误（stdout 输出 JSON 诊断）。
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from pathlib import Path

HEALTH_REL = Path("source/daily/health.json")
OUT_REL = Path("source/uptime/index.html")
DEFAULT_STATE_DIR = Path.home() / ".workbuddy" / "skills" / "cybermap-daily" / "state"
HISTORY_NAME = "health-history.json"

SITE_URL = "https://cybermap.halo26812.eu.org"
SCHEMA = 1
MAX_OBS = 52                    # 最多保留一年周检快照
WINDOW = 8                      # 观察名单/热力带回溯窗口（次周检，约 8 周）
MAX_WATCH = 24                  # 观察名单上限，避免把噪声铺满页面
VALID_STATUS = {"ok", "down", "unverified"}

CM_HEX = ('<svg viewBox="0 0 32 32" aria-hidden="true">'
          '<path d="M16 2 28 9v14l-12 7L4 23V9z" fill="none" stroke="currentColor" stroke-width="2"/>'
          '<path d="M16 8 23 12v8l-7 4-7-4v-8z" fill="currentColor" opacity=".25"/></svg>')


# ---------------------------------------------------------------- 历史归档
def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def load_history(path: Path) -> dict:
    if not path.is_file():
        return {"schema": SCHEMA, "observations": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA or not isinstance(data.get("observations"), list):
        raise ValueError("health-history.json schema 非法")
    return data


def record_snapshot(history: dict, health: dict) -> dict:
    """把当前 health.json 归档为新观测点（按 generated_at 去重，不伪造历史）。"""
    stamp = str(health.get("generated_at") or "").strip()
    if not stamp:
        raise ValueError("health.json 缺少 generated_at，无法归档")
    seen = {o.get("generated_at") for o in history["observations"]}
    if stamp in seen:
        return history
    src = health.get("sites") or {}
    if not isinstance(src, dict) or not src:
        raise ValueError("health.json 的 sites 为空，拒绝写入空快照")
    sites = {}
    for key in sorted(src):
        rec = src[key] or {}
        status = rec.get("status")
        if status not in VALID_STATUS:
            raise ValueError(f"health.json 存在非法状态：{key}={status}")
        sites[key] = {
            "name": rec.get("name") or key,
            "url": rec.get("url") or "",
            "category": rec.get("category") or "",
            "status": status,
            "http_status": rec.get("http_status"),
            "note": str(rec.get("note") or "")[:80],
        }
    observation = {
        "generated_at": stamp,
        "date": stamp[:10],
        "source": "source/daily/health.json",
        "summary": {k: health.get("summary", {}).get(k, 0)
                    for k in ("checked", "ok", "down", "unverified")},
        "sites": sites,
    }
    observations = sorted([*history["observations"], observation],
                          key=lambda o: (o.get("generated_at") or "", o.get("date") or ""))
    return {"schema": SCHEMA, "observations": observations[-MAX_OBS:]}


# ---------------------------------------------------------------- 分析
def analyze(history: dict) -> dict:
    observations = sorted(history["observations"],
                          key=lambda o: (o.get("generated_at") or "", o.get("date") or ""))
    window = observations[-WINDOW:]
    trend = []
    for o in window:
        sm = o.get("summary") or {}
        counts = {k: int(sm.get(k) or 0) for k in ("ok", "down", "unverified")}
        total = sum(counts.values()) or 1
        trend.append({
            "date": o.get("date") or o.get("generated_at", "")[:10],
            "stamp": o.get("generated_at", ""),
            "counts": counts, "total": total,
            "pct": {k: round(100.0 * v / total, 1) for k, v in counts.items()},
        })

    keys = sorted({k for o in window for k in (o.get("sites") or {})})
    watch: list[dict] = []
    for key in keys:
        seq = [(o.get("sites") or {}).get(key, {}).get("status") for o in window]
        observed = [s for s in seq if s]
        if not observed:
            continue
        down = observed.count("down")
        unv = observed.count("unverified")
        current = next((s for s in reversed(seq) if s), None)
        label = None
        if down >= 2 and current == "down":
            label = "持续失效"
        elif down >= 3:
            label = "反复失效"
        elif unv >= 4 and unv == len(observed):
            label = "长期待核对"
        if not label:
            continue
        meta = next(((o.get("sites") or {})[key] for o in reversed(window)
                     if key in (o.get("sites") or {})), {})
        watch.append({
            "key": key, "name": meta.get("name") or key,
            "url": meta.get("url") or "", "category": meta.get("category") or "",
            "label": label, "current": current, "down": down, "unverified": unv,
            "seq": seq, "note": meta.get("note") or "",
        })
    order = {"持续失效": 0, "反复失效": 1, "长期待核对": 2}
    watch.sort(key=lambda w: (order[w["label"]], -w["down"], -w["unverified"], w["name"]))
    watch = watch[:MAX_WATCH]

    latest = window[-1] if window else None
    stats = {
        "observations": len(observations),
        "window": len(window),
        "sites": len((latest or {}).get("sites") or {}),
        "ok": ((latest or {}).get("summary") or {}).get("ok", 0),
        "down": ((latest or {}).get("summary") or {}).get("down", 0),
        "unverified": ((latest or {}).get("summary") or {}).get("unverified", 0),
        "watch": len(watch),
        "last_date": (latest or {}).get("date") or "—",
        "window_size": WINDOW,
        "max_watch": MAX_WATCH,
    }
    return {"stats": stats, "trend": trend, "watch": watch}


# ---------------------------------------------------------------- 页面
def unified_nav(active: str = "/uptime/") -> tuple[str, str]:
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
 --online:#16a34a;--idle:#d97706;--bad:#dc2626;
 --mono:ui-monospace,"SFMono-Regular",monospace;
 --glow-a:rgba(56,189,248,.20);--glow-b:rgba(167,139,250,.18);
 --shadow:0 4px 18px rgba(19,32,62,.055);
}
body.night{
 --bg:#05070b;--surface:rgba(11,18,27,.82);--solid:#0b121b;
 --border:rgba(18,48,63,.9);--border2:#12303f;
 --text:#e6f5ff;--soft:#b7c9df;--muted:#8ba0bd;
 --accent:#00e5ff;--accent2:#ff2ea6;--chip:rgba(0,229,255,.12);
 --online:#39ff88;--idle:#ffb020;--bad:#ff2ea6;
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
.hero p{margin:0;color:var(--soft);font-size:15px;max-width:860px}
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
.trend{display:flex;flex-direction:column;gap:9px}
.trow{display:grid;grid-template-columns:104px 1fr 250px;gap:12px;align-items:center;font-size:12px}
.trow .day{font-family:var(--mono);color:var(--soft)}
.bar{display:flex;height:15px;border:1px solid var(--border2);border-radius:3px;overflow:hidden;background:var(--solid)}
.bar i{display:block;height:100%}
.bar .s-ok{background:var(--online)}
.bar .s-down{background:var(--bad)}
.bar .s-unverified{background:var(--idle)}
.tnum{font-family:var(--mono);color:var(--muted);font-size:11px}
.tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.tile{border:1px solid var(--border);border-radius:11px;background:var(--solid);padding:13px 15px;min-width:0}
.tile h3{margin:0 0 5px;font-size:14px}
.tile p{margin:0;font-size:11.5px;color:var(--soft);line-height:1.55}
table{width:100%;border-collapse:collapse;font-size:12px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--border);vertical-align:middle}
th{font-family:var(--mono);font-size:11px;color:var(--muted);white-space:nowrap}
td.name a{color:var(--accent)}
.pill{display:inline-block;padding:1px 7px;border-radius:11px;border:1px solid var(--border2);
 font-family:var(--mono);font-size:10px;white-space:nowrap}
.pill.down{color:var(--bad);border-color:var(--bad)}
.pill.unverified{color:var(--idle);border-color:var(--idle)}
.pill.ok{color:var(--online);border-color:var(--online)}
.heat{display:flex;gap:3px;align-items:center}
.cell{width:18px;height:18px;border-radius:2px;border:1px solid var(--border2);background:var(--solid)}
.cell.s-ok{background:var(--online)}
.cell.s-down{background:var(--bad)}
.cell.s-unverified{background:var(--idle)}
.cell.s-none{opacity:.35}
.foot{padding:30px 0 50px;color:var(--muted);font-size:12px;border-top:1px solid var(--border);margin-top:30px}
.empty{padding:22px;text-align:center;color:var(--muted);font-size:13px;border:1px dashed var(--border2);border-radius:10px}
@media(max-width:760px){.stats{grid-template-columns:repeat(2,1fr)}.tiles{grid-template-columns:1fr}
 .trow{grid-template-columns:88px 1fr}.trow .tnum{grid-column:1/-1;text-align:right}}
/* ---- 设计稿 05 号板：可用性账本赛博态（仅 body.night 生效，经典态零改动） ---- */
.dy-up-design-only{display:none!important}
body.night .dy-up-design-only{display:flex!important}
body.night::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:9999;
 background:repeating-linear-gradient(0deg,rgba(0,0,0,.12) 0 1px,transparent 1px 3px);opacity:.42}
body.night .top{top:28px;background:rgba(11,18,27,.9);border-bottom:1px solid #12303f}
body.night .top .brand,body.night .top .spacer{display:none}
body.night .top .brand.cm-u-brand{display:inline-flex!important}
body.night .btn{border-radius:2px;border-color:#12303f;background:rgba(11,18,27,.86);
 font-family:var(--mono);font-size:11px;letter-spacing:.05em}
body.night .hero h1{font-family:"CM Orbitron",sans-serif;font-weight:900;
 font-size:clamp(30px,3.4vw,44px);letter-spacing:-.02em}
body.night .hero p{font-size:13px;color:var(--muted)}
body.night .stat,body.night section.panel{border-radius:3px;border-color:#12303f}
body.night .stat b{font-family:"CM Orbitron",sans-serif;font-weight:900}
body.night .panel h2{font-family:"CM Chakra","Chakra Petch",sans-serif;font-weight:600}
body.night .note,body.night th,body.night td,body.night .tnum{font-family:"CM Chakra","Chakra Petch",sans-serif}
body.night .pill{border-radius:2px;font-family:var(--mono)}
body.night .cell{border-radius:0}
@media (prefers-reduced-motion:reduce){body.night::after{background:none}}
"""


def render_html(analysis: dict, warnings: list[str]) -> str:
    e = html.escape
    s = analysis["stats"]

    hud = (f'SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.14'
           f'</span><span class="cm-hudbar-metrics">SECTION 11 // UPTIME LEDGER · '
           f'{s["observations"]} SNAP · {s["sites"]} NODES · {s["watch"]} WATCH · LAST {e(s["last_date"])}')

    trend_rows = []
    for row in analysis["trend"]:
        parts = []
        for status in ("ok", "unverified", "down"):
            pct = row["pct"][status]
            if pct > 0:
                parts.append(f'<i class="s-{status}" style="width:{pct:.1f}%">'
                             f'<title>{status} {pct:.1f}%</title></i>')
        nums = " · ".join(f'{st}={row["counts"][st]}' for st in ("ok", "down", "unverified"))
        trend_rows.append(
            f'<div class="trow"><span class="day">{e(row["date"])}</span>'
            f'<div class="bar">{"".join(parts)}</div><span class="tnum">{nums}</span></div>')
    trend_html = ("\n".join(trend_rows) if trend_rows else
                  '<div class="empty">尚无 health.json 快照，等待首次周检归档。</div>')

    watch_rows = []
    for w in analysis["watch"]:
        cur = w["current"] or "—"
        name = (f'<a href="{e(w["url"])}" target="_blank" rel="noopener">{e(w["name"])}</a>'
                if w["url"] else e(w["name"]))
        watch_rows.append(
            f'<tr><td class="name">{name}</td><td>{e(w["category"] or "—")}</td>'
            f'<td><span class="pill {w["label"] and "down" if w["label"] != "长期待核对" else "unverified"}">'
            f'{e(w["label"])}</span></td>'
            f'<td><span class="pill {cur}">{e(cur)}</span></td>'
            f'<td class="tnum">down {w["down"]} / unverified {w["unverified"]}</td></tr>')
    watch_html = ("\n".join(watch_rows) if watch_rows else
                  '<div class="empty">当前没有满足「持续 / 反复失效」或「长期待核对」阈值的站点；'
                  '这不代表全站都在线，只表示历史样本尚未触发观察条件。</div>')

    heat_rows = []
    heads = "".join(f'<th>{e(r["date"])}</th>' for r in analysis["trend"])
    for w in analysis["watch"]:
        cells = "".join(
            f'<td><span class="cell s-{st or "none"}" title="{e(st or "未采样")}"></span></td>'
            for st in w["seq"])
        heat_rows.append(f'<tr><td class="name">{e(w["name"])}</td>{cells}</tr>')
    heat_html = (
        f'<table><thead><tr><th>站点</th>{heads}</tr></thead><tbody>{"".join(heat_rows)}</tbody></table>'
        if heat_rows else
        '<div class="empty">观察名单为空，热力带暂不渲染。样本累积后自动生成。</div>')

    short = s["window"] < 2
    sample_note = ('<p class="note">样本不足提示：当前仅归档 1 次快照，'
                   '尚不能判定「长期」异常；本页只展示原始计数，不下失效结论。'
                   'health_check 内置 7 天降频，约两周后即可形成有效窗口。</p>' if short else '')
    warn_html = (f'<p class="note">数据降级提示：{e("；".join(warnings))}</p>'
                 if warnings else "")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>站点可用性账本 · cyberMap</title>
<meta name="description" content="cyberMap 站点可用性账本：累积每周健康复检快照，呈现三态趋势、长期异常观察名单与逐站热力带，零新增探测、静态发布。">
<meta name="theme-color" content="#4f46e5">
<link rel="icon" href="/favicon.ico">
<link rel="canonical" href="{SITE_URL}/uptime/">
<style>@font-face{{font-family:"CM Orbitron";src:url("/fonts/cm-orbitron-latin.woff2") format("woff2");font-style:normal;font-weight:400 900;font-display:swap}}@font-face{{font-family:"CM Chakra";src:url("/fonts/cm-chakra-600-latin.woff2") format("woff2");font-style:normal;font-weight:600;font-display:swap}}@font-face{{font-family:"CM Mono";src:url("/fonts/cm-jetbrains-latin.woff2") format("woff2");font-style:normal;font-weight:400 700;font-display:swap}}</style>
<script>try{{if(document.cookie.split('; ').indexOf('night=1')>=0)document.documentElement.classList.add('night')}}catch(e){{}}</script>
<style>{PAGE_CSS}</style><link rel="stylesheet" href="/css/cm-unified-header.css"><script src="/js/cm-unified-header.js"></script>
</head>
<body>
<div class="cm-hudbar cm-design-only dy-up-design-only cm-u-hud cm-u-only" id="dyUpHud"><span class="cm-hudbar-dot" aria-hidden="true"></span><span class="cm-hudbar-status">{hud}</span><span class="cm-hudbar-clock">--:--:--</span><span class="cm-hudbar-tz">UTC+8</span></div>
<header class="top navbar user-info-navbar cm-u-nav">
  <div class="brand">cyberMap / uptime</div>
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
    <div class="tag">Uptime Ledger · 每周健康快照累积 · 随每日收录自动重建</div>
    <h1>站点可用性账本</h1>
    <p>健康看板回答「现在能不能打开」，账本回答「长期看谁一直不稳」。每次 health_check 的新快照按核验时间归档一次（7 天降频），构建期算出三态趋势条、观察名单与逐站热力带。全部读自站内既有证据，零新增网络探测、前端零请求，前后台都可复算。</p>
  </section>
{warn_html}{sample_note}
  <section class="stats">
    <div class="stat"><b>{s['observations']}</b><span>已归档快照</span></div>
    <div class="stat"><b>{e(s['last_date'])}</b><span>最近核验日</span></div>
    <div class="stat"><b>{s['ok']} / {s['sites']}</b><span>最近一次在线数 / 复检数</span></div>
    <div class="stat"><b>{s['watch']}</b><span>观察名单条目</span></div>
  </section>
  <section class="panel" id="up-trend">
    <h2>三态趋势</h2>
    <p class="note">按归档时间从旧到新排列，最近 {s['window']} 次周检。绿=在线、橙=待核对、洋红=疑似失效；宽度按当次复检总数归一化。</p>
    <div class="trend">
{trend_html}
    </div>
  </section>
  <section class="panel" id="up-watch">
    <h2>长期异常观察名单</h2>
    <p class="note">判定：最近窗口内「当前仍 down 且累计 down ≥ 2 次」或「累计 down ≥ 3 次」记疑似失效；连续 ≥ 4 次且全部为 unverified 记长期待核对（不是失效）。名单是人工复核线索，不自动下架任何站点。</p>
    {watch_html}
  </section>
  <section class="panel" id="up-heat">
    <h2>逐站热力带</h2>
    <p class="note">仅展示观察名单站点；灰格表示当次未采样（如新收录站点），不按在线处理。悬停格可看原始状态。</p>
    {heat_html}
  </section>
  <section class="panel" id="up-method">
    <h2>口径与边界</h2>
    <p class="note">快照源为 source/daily/health.json，由 health_check.py 每周实探生成；账本按 generated_at 去重归档到 skill state，不改动任何站点数据。三态沿用健康看板定义：ok=HTTP 2xx/3xx 或 GitHub API 200 未归档；down=404/410、域名停放、仓库归档等明确失效；unverified=本机网络策略导致的超时、代理 502/403/429，绝不算失效。窗口为最近 {s['window_size']} 次快照、名单上限 {s['max_watch']} 条，按「持续失效→反复失效→长期待核对」排序。历史不足 2 次时不下长期结论。想看当前状态请前往每日速递的健康看板，想看全量目录请前往开放数据层。</p>
  </section>
  <section class="foot">
    可用性账本只做站内既有健康证据的历史聚合，不新增网络请求、不改写任何数据源；与当前三态看板、上游活跃度、涨星曲线各自独立。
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


def validate(analysis: dict, html_text: str) -> list[str]:
    markers = ("UPTIME LEDGER", "站点可用性账本", "三态趋势",
               "长期异常观察名单", "逐站热力带", "口径与边界")
    for marker in markers:
        if marker not in html_text:
            raise ValueError(f"index.html 缺少关键内容：{marker}")
    for anchor in ("up-trend", "up-watch", "up-heat", "up-method"):
        if f'id="{anchor}"' not in html_text:
            raise ValueError(f"index.html 缺少锚点 {anchor}")
    if not analysis["trend"]:
        raise ValueError("没有任何可展示的健康快照")
    return [f"schema={SCHEMA}", f"observations={analysis['stats']['observations']}",
            f"window={analysis['stats']['window']}",
            f"sites={analysis['stats']['sites']}",
            f"watch={analysis['stats']['watch']}"]


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 cyberMap /uptime/ 站点可用性账本")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1],
                    help="cyberMap 仓库根目录")
    ap.add_argument("--state-dir", type=Path, default=DEFAULT_STATE_DIR,
                    help="health-history.json 所在目录（默认 skill state）")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args()

    repo = args.repo.resolve()
    state_file = args.state_dir.resolve() / HISTORY_NAME
    warnings: list[str] = []
    try:
        health_path = repo / HEALTH_REL
        history = load_history(state_file)
        if health_path.is_file():
            health = json.loads(health_path.read_text(encoding="utf-8"))
            if health.get("schema") != SCHEMA:
                raise ValueError("health.json schema 非法")
            history = record_snapshot(history, health)
        else:
            warnings.append(f"health.json 不存在：{HEALTH_REL}，仅按已有历史渲染")
        analysis = analyze(history)
        html_text = render_html(analysis, warnings)
        checks = validate(analysis, html_text)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1

    result = {"ok": True, "stats": analysis["stats"], "checks": checks,
              "warnings": warnings, "outputs": [str(OUT_REL)],
              "history": str(state_file)}
    if args.check:
        print(json.dumps({**result, "check_only": True}, ensure_ascii=False, indent=2))
        return 0

    try:
        if health_path.is_file() and history != load_history(state_file):
            atomic_write(state_file,
                         json.dumps(history, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
        atomic_write(repo / OUT_REL, html_text)
        if (repo / OUT_REL).read_text(encoding="utf-8") != html_text:
            raise ValueError("回读内容与校验副本不一致")
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"写入失败：{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1

    result["bytes"] = {"index.html": len(html_text.encode("utf-8")),
                       "history.json": state_file.stat().st_size if state_file.is_file() else 0}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
