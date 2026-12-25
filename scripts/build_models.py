#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cyberMap · 每日模型发布雷达生成器（/models/）

回答「今天出了哪些新模型、哪些模型有版本/发布计划变更」。
采集由每日收录流程用 WebSearch 中英文定向检索官方模型卡 / 官方仓库 /
媒体报道完成，结果落在 skill state `state/reports/models-YYYY-MM-DD.json`；
本生成器**只读**这些既有采集文件与站内已重建的 verify/sites 证据，构建期
把内容算成静态页面，前端零请求、零新增网络探测、幂等、原子写入。

数据纪律
--------
* 只搬运真实可核查的公告与来源 URL；不臆造参数、分数、发布日期或「已收录」。
* 每条可带 openness 标注开源状态：open 开源 / closed 闭源 / pending 权重待发布 /
  unknown 未标注（缺省），依据官方模型卡、仓库或公告判断，不推测。
* 雷达条目与导航收录正交：模型进入导航站仍须另走 verify pass 与 entries 流程。
* 页面不写生成时间戳、set/dict 迭代 sorted、不写 webstack.yml，--check 只校验。
* 赛博态遵循设计稿 05 号板（仅 body.night 生效，经典态零改动），
  SECTION 13 HUD，接 /css/cm-unified-header.css 契约（2026-12-25 起统一顶栏 17 入口：含周报 /weekly/ 与模型雷达 /models/）。
* 靠 _config.yml 的 ``skip_render: models/**`` 原样发布。

用法：
    python scripts/build_models.py --repo <repo>
    python scripts/build_models.py --repo <repo> --check
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from datetime import date, timedelta
from pathlib import Path

SITE_URL = "https://cybermap.halo26812.eu.org"
OUT_REL = Path("source/models")
STATE_REL = Path.home() / ".workbuddy/skills/cybermap-daily/state/reports"
SCHEMA = 1
WINDOW_DAYS = 30
REQUIRED = ("name", "vendor", "change", "release_date", "summary", "source", "source_label")
CHANGE_LABEL = {"new": "新发布", "update": "版本变更", "planned": "计划调整"}
CHANGE_CLS = {"new": "new", "update": "upd", "planned": "plan"}
OPENNESS_LABEL = {"open": "开源", "closed": "闭源", "pending": "权重待发布", "unknown": "未标注"}
OPENNESS_CLS = {"open": "open", "closed": "closed", "pending": "pending", "unknown": "unknown"}
OPENNESS_TITLE = {
    "open": "开源：权重 / 代码已按官方公告或模型卡公开可下载",
    "closed": "闭源：未公开权重，仅接口或内部可用",
    "pending": "权重待发布：官方称将开放权重，当前仅接口或公告可用",
    "unknown": "采集未确认开放状态，不推测",
}

CM_HEX = ('<svg viewBox="0 0 32 32" aria-hidden="true">'
          '<path d="M16 2 28 9v14l-12 7L4 23V9z" fill="none" stroke="currentColor" stroke-width="2"/>'
          '<path d="M16 8 23 12v8l-7 4-7-4v-8z" fill="currentColor" opacity=".25"/></svg>')


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def unified_nav(active: str) -> tuple[str, str]:
    links = [('/', '首页'), ('/daily/', '每日速递'), ('/weekly/', '周报'), ('/rank/', '插件榜'),
             ('/data/', '开放数据'), ('/recipes/', '配方库'),
             ('/compare/', '对比矩阵'), ('/picker/', '选型罗盘'),
             ('/timeline/', '采纳时间线'), ('/coverage/', '版图缺口雷达'),
             ('/constellation/', 'AI 版图星图'), ('/uptime/', '可用性账本'),
             ('/posts/', '技术文章'), ('/models/', '模型雷达'), ('/tools/', '自研工具'),
             ('/learn/', '学习中心'), ('/about/', '关于')]
    parts = []
    for href, label in links:
        cls = ' is-active' if href == active else ''
        parts.append(f'<a href="{href}" class="{cls.strip()}">{label}</a>')
    brand = ('<a class="brand cm-site-brand cm-design-only cm-u-brand cm-u-only" href="/" aria-label="cyberMap 首页">'
             + CM_HEX + '<b><i>cyber</i><em> MAP</em></b></a>')
    nav = ('<nav class="cm-site-links cm-design-only cm-u-links cm-u-only" aria-label="全站导航">'
           + ''.join(parts) + '</nav>')
    return brand, nav


def load_reports(state_dir: Path, ref_day: date) -> tuple[dict[str, list[dict]], list[str]]:
    """读最近 WINDOW_DAYS 天的 models-YYYY-MM-DD.json，按日期倒序返回。"""
    warnings: list[str] = []
    reports: dict[str, list[dict]] = {}
    if not state_dir.is_dir():
        return reports, ["模型雷达采集目录不存在"]
    start = ref_day - timedelta(days=WINDOW_DAYS - 1)
    paths = sorted(state_dir.glob("models-*.json"), reverse=True)
    for path in paths:
        m = re.fullmatch(r"models-(\d{4}-\d{2}-\d{2})\.json", path.name)
        if not m:
            continue
        try:
            day = date.fromisoformat(m.group(1))
        except ValueError:
            continue
        if day < start or day > ref_day:
            continue
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            warnings.append(f"{path.name} 解析失败：{exc}")
            continue
        items = raw.get("models") if isinstance(raw, dict) else None
        if not isinstance(items, list):
            warnings.append(f"{path.name} 缺少 models 数组")
            continue
        clean = []
        for rec in items:
            if not isinstance(rec, dict) or any(not rec.get(k) for k in REQUIRED):
                warnings.append(f"{path.name} 有条目缺必填字段，已跳过")
                continue
            if str(rec["source"]).startswith(("http://", "https://")) is False:
                warnings.append(f"{path.name} 有条目来源不是 http(s) URL，已跳过")
                continue
            row = {k: str(rec[k]).strip() for k in REQUIRED}
            opv = str(rec.get("openness") or "unknown").strip().lower()
            if opv not in OPENNESS_LABEL:
                opv = "unknown"
            row["openness"] = opv
            row["openness_note"] = str(rec.get("openness_note") or "").strip()
            clean.append(row)
        clean.sort(key=lambda r: (r["release_date"], r["name"]), reverse=True)
        if clean:
            reports[day.isoformat()] = clean
    return reports, warnings


def load_site_models(repo: Path) -> tuple[dict, list[str]]:
    """复用 build_data.collect 读取站内模型库与今日证据（零新增探测）。"""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_data import collect  # noqa: E402
    payload, warnings = collect(repo)
    return payload, warnings


def card_html(rec: dict, e) -> str:
    ch = rec["change"]
    cls = CHANGE_CLS.get(ch, "new")
    label = CHANGE_LABEL.get(ch, ch)
    op = rec.get("openness") or "unknown"
    op_cls = OPENNESS_CLS.get(op, "unknown")
    op_label = OPENNESS_LABEL.get(op, "未标注")
    op_title = OPENNESS_TITLE.get(op, OPENNESS_TITLE["unknown"])
    op_note = rec.get("openness_note") or ""
    note_html = f'<span class="opn-note">{e(op_note)}</span>' if op_note else ''
    return (
        f'<article class="card" data-change="{e(cls)}" data-openness="{e(op_cls)}">'
        f'<div class="card-top"><span class="chg {cls}">{e(label)}</span>'
        f'<span class="badges"><span class="opn {e(op_cls)}" title="{e(op_title)}">{e(op_label)}</span>'
        f'<span class="date">{e(rec["release_date"])}</span></span></div>'
        f'<h3>{e(rec["name"])}</h3>'
        f'<div class="vendor">{e(rec["vendor"])}</div>'
        f'<p class="sum">{e(rec["summary"])}</p>'
        f'{f"<p class=\"opn-line\">{note_html}</p>" if note_html else ""}'
        f'<div class="meta"><span class="srclabel">{e(rec["source_label"])}</span>'
        f'<a href="{e(rec["source"])}" target="_blank" rel="noopener noreferrer" '
        f'title="{e(rec["source"])}">查看来源 ↗</a></div>'
        '</article>'
    )


def catalog_html(sites: list[dict], e) -> str:
    if not sites:
        return '<div class="empty">今日暂无新收录的模型类条目。</div>'
    out = []
    for s in sites:
        prov = s.get("verified") or {}
        stars = prov.get("stars")
        star_html = f'<span>★{e(str(stars))}</span>' if isinstance(stars, (int, float)) else ''
        out.append(
            '<article class="cat-item">'
            f'<div class="cat-name"><a href="{e(s["url"])}" target="_blank" '
            f'rel="noopener noreferrer">{e(s["name"])}</a>'
            f'<span class="cat-date">{e(s.get("date") or "—")} 收录</span></div>'
            f'<p>{e(s.get("description") or "")}</p>'
            f'<div class="cat-meta"><span>{e(s.get("category_name") or s.get("category") or "")}</span>'
            + star_html
            + (f'<a href="{e(s["passport_url"])}">证据护照</a>' if s.get("passport_url") else '')
            + '</div></article>'
        )
    return "\n".join(out)


PAGE_CSS = r"""
*,*::before,*::after{box-sizing:border-box}
:root{
 --bg:#f4f7fc;--surface:rgba(255,255,255,.86);--solid:#fff;
 --border:rgba(15,23,42,.09);--border2:rgba(15,23,42,.15);
 --text:#1b2436;--soft:#45526b;--muted:#6b7790;
 --accent:#4f46e5;--accent2:#06b6d4;--chip:rgba(79,70,229,.09);
 --good:#0d9488;--warn:#d97706;--mono:ui-monospace,"SFMono-Regular",monospace;
 --glow-a:rgba(56,189,248,.20);--glow-b:rgba(167,139,250,.18);
 --shadow:0 4px 18px rgba(19,32,62,.055);
}
body.night{
 --bg:#05070b;--surface:rgba(11,18,27,.82);--solid:#0b121b;
 --border:rgba(18,48,63,.9);--border2:#12303f;
 --text:#e6f5ff;--soft:#b7c9df;--muted:#8ba0bd;
 --accent:#00e5ff;--accent2:#ff2ea6;--chip:rgba(0,229,255,.12);
 --good:#39ff88;--warn:#ffb020;--mono:"CM Mono","JetBrains Mono",monospace;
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
.wrap{max-width:1120px;margin:0 auto;padding:0 clamp(16px,4vw,40px)}
.top{position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:14px;
 padding:12px clamp(16px,4vw,40px);background:var(--surface);
 border-bottom:1px solid var(--border);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px)}
.top .spacer{flex:1}
.btn{display:inline-flex;align-items:center;gap:6px;padding:7px 13px;border-radius:9px;
 border:1px solid var(--border2);background:var(--solid);font-size:13px;color:var(--soft);cursor:pointer}
.btn:hover{color:var(--accent);border-color:var(--accent)}
.hero{padding:56px 0 26px}
.hero h1{margin:0 0 12px;font-size:30px;font-weight:600;letter-spacing:-.02em}
.hero p{margin:0;color:var(--soft);font-size:15px;max-width:880px}
.tag{display:inline-block;padding:3px 10px;border-radius:20px;background:var(--chip);
 color:var(--accent);font-size:12px;margin-bottom:14px}
.stats{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px;margin:8px 0 28px}
.stat{border:1px solid var(--border);border-radius:14px;background:var(--surface);
 box-shadow:var(--shadow);padding:14px 16px}
.stat b{display:block;font-size:23px;line-height:1.2;color:var(--accent)}
.stat span{font-size:12px;color:var(--muted)}
section.panel{border:1px solid var(--border);border-radius:14px;background:var(--surface);
 box-shadow:var(--shadow);padding:22px 24px;margin:0 0 22px}
.panel h2{font-size:19px;margin:0 0 6px;font-weight:600}
.panel .sub{font-size:12.5px;color:var(--muted);margin:0 0 18px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.card{border:1px solid var(--border);border-radius:12px;background:var(--solid);padding:16px 18px;min-width:0}
.card-top{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px}
.chg{display:inline-block;padding:2px 9px;border-radius:12px;font-size:11px;font-weight:700;
 background:rgba(79,70,229,.10);color:var(--accent)}
.chg.new{background:rgba(13,148,136,.12);color:var(--good)}
.chg.upd{background:rgba(217,119,6,.12);color:var(--warn)}
.chg.plan{background:rgba(255,46,166,.12);color:var(--accent2)}
.badges{display:inline-flex;align-items:center;gap:8px}
.opn{display:inline-block;padding:2px 9px;border-radius:12px;font-size:11px;font-weight:700;
 border:1px solid transparent;white-space:nowrap}
.opn.open{background:rgba(6,182,212,.14);color:#0e7490}
.opn.closed{background:rgba(100,116,139,.14);color:#475569}
.opn.pending{background:rgba(217,119,6,.12);color:var(--warn)}
.opn.unknown{background:transparent;border-color:var(--border2);color:var(--muted)}
.opn-line{margin:-4px 0 10px;font-size:11.5px;color:var(--muted);line-height:1.6}
.opn-note{display:inline-block;padding:2px 8px;border-left:2px solid var(--border2)}
.date{font-family:var(--mono);font-size:11px;color:var(--muted)}
.card h3{font-size:16px;margin:0 0 2px}
.vendor{font-size:12px;color:var(--accent2)}
.card .sum{font-size:13px;color:var(--soft);line-height:1.7;margin:10px 0 12px}
.card .meta{display:flex;flex-wrap:wrap;gap:10px;align-items:center;font-size:11px;font-family:var(--mono)}
.srclabel{padding:2px 8px;border:1px solid var(--border2);border-radius:8px;color:var(--muted)}
.card .meta a{color:var(--accent);font-weight:650}
.cat-item{border:1px solid var(--border);border-radius:10px;padding:12px 15px;background:var(--solid);margin:0 0 10px}
.cat-name{display:flex;flex-wrap:wrap;gap:10px;align-items:baseline;font-weight:600}
.cat-name a:hover{color:var(--accent)}
.cat-date{font:11px var(--mono);color:var(--muted)}
.cat-item p{margin:6px 0;font-size:12.5px;color:var(--soft)}
.cat-meta{display:flex;flex-wrap:wrap;gap:12px;font:11px var(--mono);color:var(--muted)}
.cat-meta a{color:var(--accent)}
.day-block{margin:0 0 20px}
.day-head{display:flex;align-items:center;gap:10px;margin:0 0 12px;font:600 13px var(--mono);color:var(--accent)}
.day-head::after{content:"";flex:1;height:1px;background:var(--border)}
.note{font-size:12.5px;color:var(--soft);line-height:1.8;margin:8px 0 0}
.empty{padding:22px;text-align:center;color:var(--muted);font-size:13px;border:1px dashed var(--border2);border-radius:10px}
.foot{color:var(--muted);font-size:12px;border-top:1px solid var(--border);margin-top:34px;padding:26px 0 50px}
@media(max-width:900px){.stats{grid-template-columns:repeat(3,1fr)}}
@media(max-width:760px){.stats{grid-template-columns:repeat(2,1fr)}.grid{grid-template-columns:1fr}}
/* ---- 设计稿 05 号板：模型发布雷达赛博态（仅 body.night 生效，经典态零改动） ---- */
.dy-md-design-only{display:none!important}
body.night .dy-md-design-only{display:flex!important}
body.night::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:9999;
 background:repeating-linear-gradient(0deg,rgba(0,0,0,.12) 0 1px,transparent 1px 3px);opacity:.42}
body.night .top{top:28px;background:rgba(11,18,27,.9);border-bottom:1px solid #12303f}
body.night .top .spacer{display:none}
body.night .btn{border-radius:2px;border-color:#12303f;background:rgba(11,18,27,.86);
 font-family:var(--mono);font-size:11px;letter-spacing:.05em}
body.night .hero h1{font-family:"CM Orbitron",sans-serif;font-weight:900;
 font-size:clamp(28px,3.4vw,44px);letter-spacing:-.02em}
body.night .stat,body.night section.panel,body.night .card,body.night .cat-item{border-radius:3px;border-color:#12303f}
body.night .stat b{font-family:"CM Orbitron",sans-serif;font-weight:900}
body.night .panel h2,body.night .card h3{font-family:"CM Chakra","Chakra Petch",sans-serif;font-weight:600}
body.night .chg,body.night .date,body.night .day-head,body.night .cat-meta,
body.night .srclabel,body.night .card .meta{font-family:"CM Mono",monospace;border-radius:0}
body.night .chg.new{background:rgba(57,255,136,.12);color:#39ff88}
body.night .chg.upd{background:rgba(255,176,32,.12);color:#ffb020}
body.night .chg.plan{background:rgba(255,46,166,.12);color:#ff2ea6}
body.night .opn,body.night .opn-note{font-family:"CM Mono",monospace;border-radius:0}
body.night .opn.open{background:rgba(0,229,255,.12);color:#00e5ff}
body.night .opn.closed{background:rgba(139,160,189,.14);color:#8ba0bd}
body.night .opn.pending{background:rgba(255,176,32,.12);color:#ffb020}
body.night .opn.unknown{border-color:#12303f;color:#8ba0bd}
body.night .opn-note{border-left-color:#12303f;color:#8ba0bd}
@media (prefers-reduced-motion:reduce){body.night::after{background:none}}
"""


def render_page(reports: dict[str, list[dict]], sites: list[dict],
                ref_day: str, warnings: list[str]) -> str:
    e = html.escape
    today_models = reports.get(ref_day, [])
    catalog = [s for s in sites if s.get("category") == "GPTModels"]
    today_catalog = [s for s in sites if s.get("date") == ref_day
                     and (s.get("category") == "GPTModels" or "模型" in (s.get("name") or ""))]
    total_30d = sum(len(v) for v in reports.values())
    open_today = sum(1 for r in today_models if r.get("openness") == "open")
    closed_today = sum(1 for r in today_models if r.get("openness") == "closed")
    pending_today = sum(1 for r in today_models if r.get("openness") == "pending")
    brand, nav = unified_nav('/daily/')
    today_cards = '\n'.join(card_html(r, e) for r in today_models) or (
        '<div class="empty">今日暂无经官方公告或媒体报道核实的新/变更模型（不臆造）。</div>')
    history = []
    for day in sorted(reports, reverse=True):
        if day == ref_day:
            continue
        history.append(
            f'<div class="day-block" id="md-day-{e(day)}">'
            f'<div class="day-head">{e(day)} · {len(reports[day])} 条</div>'
            '<div class="grid">' + '\n'.join(card_html(r, e) for r in reports[day]) + '</div></div>'
        )
    history_html = '\n'.join(history) or '<div class="empty">近 30 天暂无更早的模型采集归档。</div>'
    hud = (f'SECTION 13 // MODEL RELEASE RADAR · {e(ref_day)} · '
           f'{len(today_models)} TODAY · {open_today} OPEN · {closed_today} CLOSED · '
           f'{total_30d} / 30D · {len(catalog)} IN CATALOG')
    warn_html = (f'<p class="note">采集提示：{e("；".join(warnings[:5]))}</p>'
                 if warnings else '')
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>每日模型发布雷达 · cyberMap</title>
<meta name="description" content="cyberMap 每日模型发布雷达：按日核实当天新发布与版本变更的 AI 模型，附官方模型卡 / 仓库 / 媒体报道来源，与站内导航收录正交。">
<meta name="theme-color" content="#4f46e5">
<link rel="icon" href="/favicon.ico">
<link rel="canonical" href="{SITE_URL}/models/">
<style>@font-face{{font-family:"CM Orbitron";src:url("/fonts/cm-orbitron-latin.woff2") format("woff2");font-weight:400 900;font-display:swap}}@font-face{{font-family:"CM Chakra";src:url("/fonts/cm-chakra-600-latin.woff2") format("woff2");font-weight:600;font-display:swap}}@font-face{{font-family:"CM Mono";src:url("/fonts/cm-jetbrains-mono-latin.woff2") format("woff2");font-weight:400 700;font-display:swap}}</style>
<script>try{{if(document.cookie.split('; ').indexOf('night=1')>=0)document.documentElement.classList.add('night')}}catch(e){{}}</script>
<style>{PAGE_CSS}</style><link rel="stylesheet" href="/css/cm-unified-header.css"><script src="/js/cm-unified-header.js"></script>
</head>
<body>
<div class="cm-hudbar cm-design-only dy-md-design-only cm-u-hud cm-u-only" id="mdHud"><span class="cm-hudbar-dot" aria-hidden="true"></span><span class="cm-hudbar-status">SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.15</span><span class="cm-hudbar-metrics">{hud}</span><span class="cm-hudbar-clock">--:--:--</span><span class="cm-hudbar-tz">UTC+8</span></div>
<header class="top navbar user-info-navbar cm-u-nav">
{brand}
{nav}
<div class="spacer"></div>
<span class="cm-u-util">
  <a class="btn" href="/daily/" title="回到每日 AI 速递">每日速递</a>
  <button class="btn" id="themeBtn" type="button">切换主题</button>
</span>
</header>
<div class="wrap">
  <section class="hero">
    <div class="tag">MODEL RELEASE RADAR · 每日采集 · 来源可核查 · 随每日收录重建</div>
    <h1>每日模型发布雷达</h1>
    <p>每天搜集当天新发布与版本变更的 AI 模型，逐条附官方模型卡、官方仓库或媒体报道来源。雷达记录「模型动态」，与导航站收录正交：要进入站内导航，仍须另走 verify pass 与去重核验。</p>
  </section>
  <section class="stats">
    <div class="stat"><b>{len(today_models)}</b><span>{e(ref_day)} 新/变更模型</span></div>
    <div class="stat"><b>{open_today}</b><span>其中开源</span></div>
    <div class="stat"><b>{closed_today}</b><span>其中闭源</span></div>
    <div class="stat"><b>{pending_today}</b><span>权重待发布</span></div>
    <div class="stat"><b>{total_30d}</b><span>近 30 天模型动态</span></div>
    <div class="stat"><b>{len(catalog)}</b><span>站内大语言模型库条目</span></div>
  </section>
  <section class="panel" id="md-today">
    <h2>今日模型发布 / 变更</h2>
    <p class="sub">基准日 {e(ref_day)} · release_date 为官方发布日，采集日与发布日可能不同；计划调整明确标注「尚未发布」。</p>
    <div class="grid">
{today_cards}
    </div>
    {warn_html}
  </section>
  <section class="panel" id="md-catalog">
    <h2>站内模型库 · 今日新增与证据</h2>
    <p class="sub">来自 webstack.yml 大语言模型分类与 verify.json 既有证据（{e(ref_day)} 新增 {len(today_catalog)} 条），与上方雷达条目互不混同。</p>
{catalog_html(today_catalog, e)}
  </section>
  <section class="panel" id="md-history">
    <h2>近 30 天模型动态归档</h2>
    <p class="sub">按采集日倒序，逐日保留真实来源；不存在的日期不补造条目。</p>
{history_html}
  </section>
  <section class="panel" id="md-method">
    <h2>口径与边界</h2>
    <p class="note">① 采集：每日收录流程用 WebSearch 中英文定向检索当天新发布 / 版本变更模型，优先官方模型卡（Hugging Face / 魔搭）、官方仓库与 GitHub Release，其次可核查的媒体报道，写明来源性质与原始 URL。</p>
    <p class="note">② 严谨性：只搬运已公开文本中的模型名称、厂商、日期与客观摘要，不臆造参数、评测分数、权重可用性或发布时间；模型上线接口但尚未开放权重时明确标注。</p>
    <p class="note">③ 边界：本页记录模型动态，不自动改写 webstack.yml 与站内分类；模型官方页 / 仓库若要加入导航，仍须通过每日收录的 HTTP 实探、GitHub API、AI 相关性与去重验证（verify pass）。</p>
    <p class="note">④ 开源 / 闭源标注：采集时按官方模型卡、仓库或公告判断并写入 <code>openness</code> 字段——<b>开源</b>（权重 / 代码已公开可下载）、<b>闭源</b>（未公开权重，仅接口或内部可用）、<b>权重待发布</b>（官方称将开放但当前仅接口 / 公告可用）、<b>未标注</b>（采集未确认，不推测）；徽章悬停给出该分类定义，摘要与 <code>openness_note</code> 保留官方原话线索。</p>
    <p class="note">⑤ 实现：构建期只读 skill state 的 models-YYYY-MM-DD.json 与站内既有证据，零新增网络探测、幂等、前端零请求。</p>
  </section>
  <section class="foot">模型发布雷达与每日速递、版图缺口雷达、开放数据层正交：这里回答「今天模型世界发生了什么」，那边回答「我们收录了什么、还缺什么」。</section>
</div>
<script>
(function(){{
  function isNight(){{return document.cookie.split('; ').indexOf('night=1')>=0}}
  function apply(){{document.body.classList.toggle('night',isNight())}}
  apply();
  var tb=document.getElementById('themeBtn');
  if(tb)tb.addEventListener('click',function(){{
    document.cookie='night='+(isNight()?'0':'1')+';path=/;max-age=31536000';apply();
  }});
}})();
</script>
</body>
</html>
"""


def validate(html_text: str, ref_day: str, today_count: int) -> list[str]:
    markers = ["SECTION 13", "模型发布雷达", 'id="md-today"', 'id="md-catalog"',
               'id="md-history"', 'id="md-method"', "开源 / 闭源标注", ref_day]
    if today_count:
        markers.append('class="opn ')
    for marker in markers:
        if marker not in html_text:
            raise ValueError(f"产物缺少关键内容：{marker}")
    return [f"schema={SCHEMA}", f"ref_day={ref_day}", f"today={today_count}"]


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 cyberMap /models/ 每日模型发布雷达")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args()

    repo = args.repo.resolve()
    try:
        payload, site_warnings = load_site_models(repo)
        sites = payload.get("sites") or []
        dates = sorted({s.get("date") for s in sites if s.get("date")})
        report_days = [m.group(1) for p in STATE_REL.glob("models-*.json")
                       if (m := re.fullmatch(r"models-(\d{4}-\d{2}-\d{2})\.json", p.name))]
        ref_day = max(dates + report_days) if (dates or report_days) else date.today().isoformat()
        reports, warnings = load_reports(STATE_REL, date.fromisoformat(ref_day))
        warnings = site_warnings[:3] + warnings
        today_count = len(reports.get(ref_day, []))
        page = render_page(reports, sites, ref_day, warnings)
        checks = validate(page, ref_day, today_count)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1

    today_models = reports.get(ref_day, [])
    result = {"ok": True, "schema": SCHEMA,
              "stats": {"ref_day": ref_day, "today": today_count,
                        "open": sum(1 for r in today_models if r.get("openness") == "open"),
                        "closed": sum(1 for r in today_models if r.get("openness") == "closed"),
                        "pending": sum(1 for r in today_models if r.get("openness") == "pending"),
                        "unknown": sum(1 for r in today_models if r.get("openness") == "unknown"),
                        "days": len(reports),
                        "total_30d": sum(len(v) for v in reports.values()),
                        "catalog": sum(1 for s in sites if s.get("category") == "GPTModels")},
              "checks": checks, "warnings": warnings[:10],
              "outputs": [str(OUT_REL / "index.html")]}
    if args.check:
        print(json.dumps({**result, "check_only": True}, ensure_ascii=False, indent=2))
        return 0
    try:
        atomic_write(repo / OUT_REL / "index.html", page)
        if (repo / OUT_REL / "index.html").read_text(encoding="utf-8") != page:
            raise ValueError("回读内容与校验副本不一致")
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"写入失败：{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1
    result["bytes"] = len(page.encode("utf-8"))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
