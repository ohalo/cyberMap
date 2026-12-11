#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cyberMap · 技术文章栏目生成器（/posts/）

把会话沉淀的原创实测文章（source/_data/posts/*.md，带 front-matter）渲染为
静态页面：列表页 + 每篇一个详情页。这是公众号推广文在站内的落地页，
让「读者看完推广 → 点进站内深读」的链路闭合。

与其它产物正交：每日速递回答「今天收了什么」，文章栏目回答「我们实测得出了什么结论」。

设计约束
--------
* 零新增依赖、零新增网络探测：自带极简 Markdown 渲染器（仅标准库），
  只读 source/_data/posts/*.md，绝不发请求、不碰 webstack.yml。
* 幂等：页面不写生成时间戳；文章按 (order, slug) 稳定排序；所有 set/dict
  迭代显式 sorted；原子写入；--check 只校验不写；PYTHONHASHSEED 漂移下字节一致。
* 站内闭环保留：每篇文章末尾的 cyberMap 引流尾注原样渲染（这是推广闭环的核心），
  列表页与详情页均带全站顶栏与「看每日速递」等站内入口。
* 赛博态遵循设计稿 05 号板（仅 body.night 生效，经典态零改动），
  顶栏接 /css/cm-unified-header.css 契约，SECTION 12 HUD。
* 靠 _config.yml 的 ``skip_render: posts/**`` 原样发布，不改主题。

由用户级 skill `cybermap-daily` 的 add 在每日收录成功后自动调用（置于
build_uptime 之后，第 16 步）；也可手动：

    python scripts/build_posts.py --repo <repo>
    python scripts/build_posts.py --repo <repo> --check

退出码：0 成功；1 数据/参数/写入错误（stdout 输出 JSON 诊断）。
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from pathlib import Path

POSTS_REL = Path("source/_data/posts")
OUT_REL = Path("source/posts")
SITE_URL = "https://cybermap.halo26812.eu.org"
SCHEMA = 1

CM_HEX = ('<svg viewBox="0 0 32 32" aria-hidden="true">'
          '<path d="M16 2 28 9v14l-12 7L4 23V9z" fill="none" stroke="currentColor" stroke-width="2"/>'
          '<path d="M16 8 23 12v8l-7 4-7-4v-8z" fill="currentColor" opacity=".25"/></svg>')


# ---------------------------------------------------------------- 工具
def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def parse_front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        raise ValueError("文章缺少 front-matter")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise ValueError("front-matter 未闭合")
    fm: dict = {}
    for line in text[4:end].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip()
    body = text[end + 5:].lstrip("\n")
    return fm, body


def load_posts(repo: Path) -> list[dict]:
    root = repo / POSTS_REL
    posts: list[dict] = []
    if not root.is_dir():
        return posts
    for path in sorted(root.glob("*.md")):
        fm, body = parse_front_matter(path.read_text(encoding="utf-8"))
        title = fm.get("title") or path.stem
        for key in ("title", "date", "category", "summary", "slug"):
            if not fm.get(key):
                raise ValueError(f"{path.name} 缺少字段 {key}")
        posts.append({
            "title": title,
            "date": fm["date"],
            "category": fm.get("category") or "未分类",
            "tags": [t.strip() for t in fm.get("tags", "").split(",") if t.strip()],
            "summary": fm["summary"],
            "slug": re.sub(r"[^A-Za-z0-9_-]", "", fm["slug"]) or path.stem,
            "order": int(fm.get("order", 99)),
            "body": body,
            "reading_min": max(1, round(len(re.sub(r"\s", "", body)) / 400)),
        })
    posts.sort(key=lambda p: (p["order"], p["slug"]))
    return posts


# ---------------------------------------------------------------- 极简 Markdown 渲染
def _inline(text: str) -> str:
    """行内格式：先 escape，再依次处理 行内码/粗体/斜体/链接。"""
    e = html.escape
    # 用占位符保护行内代码，避免其内部的 * 被当斜体
    codes: list[str] = []

    def _code(m: re.Match) -> str:
        codes.append(f'<code>{e(m.group(1))}</code>')
        return f"\x00CODE{len(codes)-1}\x00"

    s = re.sub(r"`([^`]+)`", _code, text)
    s = e(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    # 裸链接自动识别（https://...），仅 http(s)
    def _link(m: re.Match) -> str:
        return f'<a href="{m.group(0)}" target="_blank" rel="noopener">{m.group(0)}</a>'
    s = re.sub(r"https?://[^\s<]+", _link, s)
    for i, c in enumerate(codes):
        s = s.replace(f"\x00CODE{i}\x00", c)
    return s


def md_to_html(md: str) -> str:
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()
        # 代码块
        if stripped.startswith("```"):
            i += 1
            buf: list[str] = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(html.escape(lines[i]))
                i += 1
            i += 1
            out.append(f'<pre><code>{chr(10).join(buf)}</code></pre>')
            continue
        # 标题
        hm = re.match(r"^(#{1,6})\s+(.+)$", line)
        if hm:
            lvl = len(hm.group(1))
            out.append(f'<h{lvl}>{_inline(hm.group(2).strip())}</h{lvl}>')
            i += 1
            continue
        # 水平线
        if re.fullmatch(r"-{3,}|\*{3,}", stripped):
            out.append('<hr>')
            i += 1
            continue
        # 表格：当前行与下一行含 |
        if "|" in line and i + 1 < n and re.match(r"^\s*\|?[\s:|-]+\|", lines[i + 1]):
            def cells(row: str) -> list[str]:
                parts = [c.strip() for c in row.strip().strip("|").split("|")]
                return parts
            head = cells(line)
            i += 2  # 跳过分隔行
            rows: list[list[str]] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(cells(lines[i]))
                i += 1
            thead = "".join(f"<th>{_inline(c)}</th>" for c in head)
            tbody = "".join(
                "<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in row) + "</tr>"
                for row in rows)
            out.append(f'<div class="tbl"><table><thead><tr>{thead}</tr></thead>'
                       f'<tbody>{tbody}</tbody></table></div>')
            continue
        # 引用
        if stripped.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(_inline(lines[i].strip().lstrip(">").strip()))
                i += 1
            out.append(f'<blockquote>{"<br>".join(buf)}</blockquote>')
            continue
        # 有序列表
        if re.match(r"^\d+\.\s+", line):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i]):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i]).strip())
                i += 1
            out.append('<ol>' + "".join(f"<li>{_inline(x)}</li>" for x in items) + '</ol>')
            continue
        # 无序列表
        if re.match(r"^[-*]\s+", line):
            items = []
            while i < n and re.match(r"^[-*]\s+", lines[i]):
                items.append(re.sub(r"^[-*]\s+", "", lines[i]).strip())
                i += 1
            out.append('<ul>' + "".join(f"<li>{_inline(x)}</li>" for x in items) + '</ul>')
            continue
        # 空行
        if not stripped:
            i += 1
            continue
        # 段落：合并到下一个空行/块级起始
        para = [line.strip()]
        i += 1
        while i < n and lines[i].strip() and not re.match(
                r"^(#{1,6}\s|>|```|\d+\.\s|[-*]\s|-{3,}|\*{3,})", lines[i]) \
                and not ("|" in lines[i] and i + 1 < n and re.match(r"^\s*\|?[\s:|-]+\|", lines[i + 1])):
            para.append(lines[i].strip())
            i += 1
        out.append(f'<p>{" ".join(_inline(x) for x in para)}</p>')
    return "\n".join(out)


# ---------------------------------------------------------------- 页面公共
def unified_nav(active: str) -> tuple[str, str]:
    links = [('/', '首页'), ('/daily/', '每日速递'), ('/rank/', '插件榜'),
             ('/data/', '开放数据'), ('/recipes/', '配方库'),
             ('/compare/', '对比矩阵'), ('/picker/', '选型罗盘'),
             ('/timeline/', '采纳时间线'), ('/coverage/', '版图缺口雷达'),
             ('/constellation/', 'AI 版图星图'), ('/uptime/', '可用性账本'),
             ('/posts/', '技术文章'), ('/tools/', '自研工具'),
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


PAGE_CSS = r"""
*,*::before,*::after{box-sizing:border-box}
:root{
 --bg:#f4f7fc;--surface:rgba(255,255,255,.86);--solid:#fff;
 --border:rgba(15,23,42,.09);--border2:rgba(15,23,42,.15);
 --text:#1b2436;--soft:#45526b;--muted:#6b7790;
 --accent:#4f46e5;--accent2:#06b6d4;--chip:rgba(79,70,229,.09);
 --mono:ui-monospace,"SFMono-Regular",monospace;
 --glow-a:rgba(56,189,248,.20);--glow-b:rgba(167,139,250,.18);
 --shadow:0 4px 18px rgba(19,32,62,.055);
}
body.night{
 --bg:#05070b;--surface:rgba(11,18,27,.82);--solid:#0b121b;
 --border:rgba(18,48,63,.9);--border2:#12303f;
 --text:#e6f5ff;--soft:#b7c9df;--muted:#8ba0bd;
 --accent:#00e5ff;--accent2:#ff2ea6;--chip:rgba(0,229,255,.12);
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
.wrap{max-width:1120px;margin:0 auto;padding:0 clamp(16px,4vw,40px)}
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
.filters{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 22px}
.fchip{padding:6px 14px;border-radius:20px;border:1px solid var(--border2);background:var(--solid);
 font-size:12px;color:var(--soft);cursor:pointer;transition:.15s}
.fchip:hover,.fchip.on{color:var(--accent);border-color:var(--accent);background:var(--chip)}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.card{border:1px solid var(--border);border-radius:14px;background:var(--surface);box-shadow:var(--shadow);
 padding:20px 22px;min-width:0;display:flex;flex-direction:column;transition:.18s}
.card:hover{transform:translateY(-3px);border-color:var(--accent)}
.card .cat{font-family:var(--mono);font-size:10.5px;color:var(--accent2);letter-spacing:.08em}
.card h2{font-size:17px;line-height:1.45;margin:8px 0 10px;font-weight:600}
.card h2 a:hover{color:var(--accent)}
.card .sum{font-size:13px;color:var(--soft);line-height:1.7;flex:1;
 display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.card .meta{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:14px;
 font-size:11px;color:var(--muted);font-family:var(--mono)}
.card .tagx{padding:2px 8px;border:1px solid var(--border2);border-radius:10px}
section.panel{border:1px solid var(--border);border-radius:14px;background:var(--surface);
 box-shadow:var(--shadow);padding:22px 24px;margin:0 0 22px}
.article{max-width:820px}
.article h1{font-size:29px;line-height:1.35;margin:0 0 14px;font-weight:600;letter-spacing:-.02em}
.article .lead{display:flex;flex-wrap:wrap;gap:10px;align-items:center;color:var(--muted);
 font-size:12px;font-family:var(--mono);padding-bottom:18px;border-bottom:1px solid var(--border);margin-bottom:8px}
.article .lead .tagx{padding:3px 10px;border:1px solid var(--border2);border-radius:12px}
.article .body{font-size:15px;line-height:1.85;color:var(--soft)}
.article .body h2{font-size:21px;color:var(--text);margin:34px 0 12px;font-weight:600;
 padding-left:12px;border-left:3px solid var(--accent)}
.article .body h3{font-size:17px;color:var(--text);margin:24px 0 10px;font-weight:600}
.article .body p{margin:0 0 16px}
.article .body strong{color:var(--text)}
.article .body blockquote{margin:16px 0;padding:12px 18px;border-left:3px solid var(--accent2);
 background:var(--chip);border-radius:0 8px 8px 0;font-size:13px;color:var(--soft)}
.article .body code{font-family:var(--mono);font-size:12.5px;background:var(--chip);
 padding:2px 6px;border-radius:4px;color:var(--accent)}
.article .body pre{background:#070d16;border:1px solid var(--border2);border-radius:8px;
 padding:16px;overflow:auto;margin:18px 0}
.article .body pre code{background:none;padding:0;color:#b7c9df;line-height:1.6;font-size:12px}
.article .body ul,.article .body ol{margin:0 0 16px;padding-left:24px}
.article .body li{margin:6px 0}
.article .body hr{border:0;border-top:1px solid var(--border);margin:28px 0}
.article .body .tbl{overflow:auto;margin:18px 0}
.article .body table{width:100%;border-collapse:collapse;font-size:13px;min-width:440px}
.article .body th,.article .body td{padding:9px 12px;border:1px solid var(--border2);text-align:left}
.article .body th{background:var(--chip);color:var(--accent);font-family:var(--mono);font-size:12px}
.article .body a{color:var(--accent);text-decoration:underline;word-break:break-all}
.crumb{font-size:12px;color:var(--muted);margin-bottom:18px;font-family:var(--mono)}
.crumb a:hover{color:var(--accent)}
.pager{display:flex;justify-content:space-between;gap:12px;margin-top:26px;flex-wrap:wrap}
.pager a{flex:1;min-width:220px;padding:14px 18px;border:1px solid var(--border2);border-radius:10px;
 background:var(--solid);font-size:13px;color:var(--soft)}
.pager a:hover{border-color:var(--accent);color:var(--accent)}
.pager .nx{text-align:right}
.cta{margin-top:26px;padding:18px 20px;border:1px solid var(--border);border-radius:10px;
 background:var(--chip);font-size:13px;color:var(--soft);line-height:1.8}
.cta a{color:var(--accent);text-decoration:underline}
.foot{color:var(--muted);font-size:12px;border-top:1px solid var(--border);margin-top:34px;padding:26px 0 50px}
.empty{padding:22px;text-align:center;color:var(--muted);font-size:13px;border:1px dashed var(--border2);border-radius:10px}
@media(max-width:760px){.stats{grid-template-columns:repeat(2,1fr)}.grid{grid-template-columns:1fr}
 .article .body{font-size:14px}.pager a{min-width:100%}}
/* ---- 设计稿 05 号板：技术文章赛博态（仅 body.night 生效，经典态零改动） ---- */
.dy-ps-design-only{display:none!important}
body.night .dy-ps-design-only{display:flex!important}
body.night::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:9999;
 background:repeating-linear-gradient(0deg,rgba(0,0,0,.12) 0 1px,transparent 1px 3px);opacity:.42}
body.night .top{top:28px;background:rgba(11,18,27,.9);border-bottom:1px solid #12303f}
body.night .top .brand,body.night .top .spacer{display:none}
body.night .top .brand.cm-u-brand{display:inline-flex!important}
body.night .btn{border-radius:2px;border-color:#12303f;background:rgba(11,18,27,.86);
 font-family:var(--mono);font-size:11px;letter-spacing:.05em}
body.night .hero h1,.body.night .article h1{font-family:"CM Orbitron",sans-serif;font-weight:900;
 font-size:clamp(28px,3.4vw,44px);letter-spacing:-.02em}
body.night .stat,body.night section.panel,body.night .card{border-radius:3px;border-color:#12303f}
body.night .stat b{font-family:"CM Orbitron",sans-serif;font-weight:900}
body.night .card h2,body.night .article .body h2{font-family:"CM Chakra","Chakra Petch",sans-serif;font-weight:600}
body.night .card .cat,body.night .card .meta,body.night .crumb,body.night .article .lead{font-family:"CM Mono",monospace}
body.night .fchip{border-radius:2px;font-family:var(--mono)}
body.night .article .body{border-left-color:#12303f}
body.night .article .body th{font-family:"CM Mono",monospace}
@media (prefers-reduced-motion:reduce){body.night::after{background:none}}
"""

SCRIPT = r"""
(function(){{
  function isNight(){{return document.cookie.split('; ').indexOf('night=1')>=0}}
  function apply(){{document.body.classList.toggle('night',isNight())}}
  apply();
  var tb=document.getElementById('themeBtn');
  if(tb)tb.addEventListener('click',function(){{
    document.cookie='night='+(isNight()?'0':'1')+';path=/;max-age=31536000';apply();
  }});
  document.querySelectorAll('.fchip').forEach(function(c){{
    c.addEventListener('click',function(){{
      var f=c.getAttribute('data-cat')||'all';
      document.querySelectorAll('.fchip').forEach(function(x){{x.classList.remove('on')}});
      c.classList.add('on');
      document.querySelectorAll('.card').forEach(function(card){{
        card.style.display=(f==='all'||card.getAttribute('data-cat')===f)?'':'none';
      }});
    }});
  }});
}})();
"""


def page_shell(title: str, description: str, hud_mid: str, body_inner: str,
               active: str) -> str:
    brand, nav = unified_nav(active)
    hud = (f'SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.15'
           f'</span><span class="cm-hudbar-metrics">{hud_mid}')
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} · cyberMap</title>
<meta name="description" content="{html.escape(description)}">
<meta name="theme-color" content="#4f46e5">
<link rel="icon" href="/favicon.ico">
<style>@font-face{{font-family:"CM Orbitron";src:url("/fonts/cm-orbitron-latin.woff2") format("woff2");font-style:normal;font-weight:400 900;font-display:swap}}@font-face{{font-family:"CM Chakra";src:url("/fonts/cm-chakra-600-latin.woff2") format("woff2");font-style:normal;font-weight:600;font-display:swap}}@font-face{{font-family:"CM Mono";src:url("/fonts/cm-jetbrains-mono-latin.woff2") format("woff2");font-style:normal;font-weight:400 700;font-display:swap}}</style>
<script>try{{if(document.cookie.split('; ').indexOf('night=1')>=0)document.documentElement.classList.add('night')}}catch(e){{}}</script>
<style>{PAGE_CSS}</style><link rel="stylesheet" href="/css/cm-unified-header.css"><script src="/js/cm-unified-header.js"></script>
</head>
<body>
<div class="cm-hudbar cm-design-only dy-ps-design-only cm-u-hud cm-u-only" id="dyPsHud"><span class="cm-hudbar-dot" aria-hidden="true"></span><span class="cm-hudbar-status">{hud}</span><span class="cm-hudbar-clock">--:--:--</span><span class="cm-hudbar-tz">UTC+8</span></div>
<header class="top navbar user-info-navbar cm-u-nav">
{brand}<span class="spacer"></span>{nav}
<span class="cm-u-util"><a class="btn" href="/daily/">看每日速递</a><button class="btn" id="themeBtn" type="button">切换主题</button></span>
</header>
<div class="wrap">
"""


def render_index(posts: list[dict]) -> tuple[str, list[str]]:
    e = html.escape
    cats = sorted({p["category"] for p in posts})
    total = len(posts)
    hud = (f'SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.15'
           f'</span><span class="cm-hudbar-metrics">SECTION 12 // TECH ARTICLES · '
           f'{total} POSTS · {len(cats)} CATS · LAST {e(max((p["date"] for p in posts), default="—"))}')
    chips = ['<button class="fchip on" data-cat="all" type="button">全部</button>']
    chips += [f'<button class="fchip" data-cat="{e(c)}" type="button">{e(c)}</button>' for c in cats]
    cards = []
    for p in posts:
        tags = "".join(f'<span class="tagx">{e(t)}</span>' for t in p["tags"])
        cards.append(
            f'<article class="card" data-cat="{e(p["category"])}">'
            f'<div class="cat">// {e(p["category"])}</div>'
            f'<h2><a href="/posts/{p["slug"]}/">{e(p["title"])}</a></h2>'
            f'<p class="sum">{e(p["summary"])}</p>'
            f'<div class="meta"><span>{e(p["date"])}</span><span>· {p["reading_min"]} min</span>'
            + "".join(f'<span class="tagx">{e(t)}</span>' for t in p["tags"]) + '</div></article>')
    grid = "\n".join(cards) if cards else '<div class="empty">暂无文章。</div>'
    brand, nav = unified_nav('/posts/')
    html_text = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>技术文章 · cyberMap</title>
<meta name="description" content="cyberMap 技术文章：本地大模型引擎实测、踩坑排障与深度评测，结论先行、数据可复算，公众号推广文的站内落地页。">
<meta name="theme-color" content="#4f46e5">
<link rel="icon" href="/favicon.ico">
<link rel="canonical" href="{SITE_URL}/posts/">
<style>@font-face{{font-family:"CM Orbitron";src:url("/fonts/cm-orbitron-latin.woff2") format("woff2");font-weight:400 900;font-display:swap}}@font-face{{font-family:"CM Chakra";src:url("/fonts/cm-chakra-600-latin.woff2") format("woff2");font-weight:600;font-display:swap}}@font-face{{font-family:"CM Mono";src:url("/fonts/cm-jetbrains-latin.woff2") format("woff2");font-weight:400 700;font-display:swap}}</style>
<script>try{{if(document.cookie.split('; ').indexOf('night=1')>=0)document.documentElement.classList.add('night')}}catch(e){{}}</script>
<style>{PAGE_CSS}</style><link rel="stylesheet" href="/css/cm-unified-header.css"><script src="/js/cm-unified-header.js"></script>
</head>
<body>
<div class="cm-hudbar cm-design-only dy-ps-design-only cm-u-hud cm-u-only" id="psHud"><span class="cm-hudbar-dot" aria-hidden="true"></span><span class="cm-hudbar-status">SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.15</span><span class="cm-hudbar-metrics">SECTION 12 // TECH ARTICLES · {len(posts)} POSTS · {len(set(p['category'] for p in posts))} CATS · LATEST {posts[-1]['date'] if posts else '—'}</span><span class="cm-hudbar-clock">--:--:--</span><span class="cm-hudbar-tz">UTC+8</span></div>
<header class="top navbar user-info-navbar cm-u-nav">
{brand}<span class="spacer"></span>
<a class="btn" href="/daily/">看每日速递</a>
<button class="btn" id="themeBtn" type="button">切换主题</button>
{nav}
</header>
<div class="wrap">
  <section class="hero">
    <div class="tag">TECH ARTICLES · 实测 · 排障 · 评测 · 随每日收录自动重建</div>
    <h1>技术文章</h1>
    <p>公众号推广文在站内的深读落地页。每篇都是真实环境下的原创实测：结论先行、数据可复算、配置可复用。点开文章读全文，回到每日速递看今天又收了什么。</p>
  </section>
  <section class="stats">
    <div class="stat"><b>{len(posts)}</b><span>已发布文章</span></div>
    <div class="stat"><b>{len(set(p['category'] for p in posts))}</b><span>主题分类</span></div>
    <div class="stat"><b>{posts[0]['date'] if posts else '—'}</b><span>最新发布日</span></div>
    <div class="stat"><b>M3 Ultra</b><span>实测平台</span></div>
  </section>
  <div class="filters" id="psFilters">
    <span class="fchip on" data-cat="all">全部</span>
    {''.join(f'<span class="fchip" data-cat="{html.escape(c)}">{html.escape(c)}</span>' for c in sorted(set(p['category'] for p in posts)))}
  </div>
  <div class="grid" id="psGrid">
{grid}
  </div>
  <section class="foot">
    技术文章与每日速递、开放数据、可用性账本正交：这里沉淀「我们实测得出的结论」，那边记录「今天收录了什么」。所有文章为原创实测，数据来自真实环境。
  </section>
</div>
<script>
(function(){{
  function isNight(){{return document.cookie.split('; ').indexOf('night=1')>=0}}
  function apply(){{document.body.classList.toggle('night',isNight())}}
  apply();
  document.getElementById('themeBtn').addEventListener('click',function(){{
    document.cookie='night='+(isNight()?'0':'1')+';path=/;max-age=31536000';apply();
  }});
  var chips=document.querySelectorAll('#psFilters .fchip');
  var cards=document.querySelectorAll('#psGrid .card');
  chips.forEach(function(ch){{ch.addEventListener('click',function(){{
    chips.forEach(function(x){{x.classList.remove('on')}});ch.classList.add('on');
    var cat=ch.getAttribute('data-cat');
    cards.forEach(function(c){{
      c.style.display=(cat==='all'||c.querySelector('.cat')&&c.querySelector('.cat').textContent===cat)?'':'none';
    }});
  }})}});
}})();
</script>
</body>
</html>
"""
    return html_text


def render_detail(post: dict, prev: dict | None, nxt: dict | None) -> str:
    e = html.escape
    body = md_to_html(post["body"])
    brand, nav = unified_nav('/posts/')
    crumbs = (f'<div class="crumb"><a href="/">首页</a> / <a href="/posts/">技术文章</a> / '
              f'{e(post["category"])} / {e(post["title"])}</div>')
    tags = "".join(f'<span class="tagx">{e(t)}</span>' for t in post["tags"])
    pager_parts = []
    if prev:
        pager_parts.append(f'<a href="/posts/{prev["slug"]}/">← 上一篇：{e(prev["title"])}</a>')
    else:
        pager_parts.append('<span></span>')
    if nxt:
        pager_parts.append(f'<a class="nx" href="/posts/{nxt["slug"]}/">下一篇：{e(nxt["title"])} →</a>')
    else:
        pager_parts.append('<span></span>')
    html_text = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(post['title'])} · cyberMap 技术文章</title>
<meta name="description" content="{e(post['summary'])}">
<meta name="theme-color" content="#4f46e5">
<link rel="icon" href="/favicon.ico">
<link rel="canonical" href="{SITE_URL}/posts/{post['slug']}/">
<style>@font-face{{font-family:"CM Orbitron";src:url("/fonts/cm-orbitron-latin.woff2") format("woff2");font-weight:400 900;font-display:swap}}@font-face{{font-family:"CM Chakra";src:url("/fonts/cm-chakra-600-latin.woff2") format("woff2");font-weight:600;font-display:swap}}@font-face{{font-family:"CM Mono";src:url("/fonts/cm-jetbrains-latin.woff2") format("woff2");font-weight:400 700;font-display:swap}}</style>
<script>try{{if(document.cookie.split('; ').indexOf('night=1')>=0)document.documentElement.classList.add('night')}}catch(e){{}}</script>
<style>{PAGE_CSS}</style><link rel="stylesheet" href="/css/cm-unified-header.css"><script src="/js/cm-unified-header.js"></script>
</head>
<body>
<div class="cm-hudbar cm-design-only dy-ps-design-only cm-u-hud cm-u-only" id="dyPsHud"><span class="cm-hudbar-dot" aria-hidden="true"></span><span class="cm-hudbar-status">SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.15</span><span class="cm-hudbar-metrics">SECTION 12 // ARTICLE · {e(post['category'])} · {post['reading_min']} MIN · {e(post['date'])}</span><span class="cm-hudbar-clock">--:--:--</span><span class="cm-hudbar-tz">UTC+8</span></div>
<header class="top navbar user-info-navbar cm-u-nav">
{brand}<span class="spacer"></span>
<a class="btn" href="/posts/">全部文章</a><a class="btn" href="/daily/">每日速递</a>
<button class="btn" id="themeBtn" type="button">切换主题</button>
{nav}
</header>
<div class="wrap">
<section class="article">
{crumbs}
<h1>{e(post['title'])}</h1>
<div class="lead"><span>{e(post['date'])}</span><span>· {e(post['category'])}</span><span>· {post['reading_min']} min read</span>{tags}</div>
<div class="body">
{body}
</div>
<div class="pager">{''.join(pager_parts)}</div>
<div class="cta">这篇实测的完整数据与配置模板、以及每天新收录的 AI 项目与验证回执，都在 cyberMap：<a href="/daily/">每日速递</a> · <a href="/data/">开放数据</a> · <a href="/learn/">学习中心</a></div>
</section>
<section class="foot">技术文章为原创实测，结论与数据可复算；与每日速递的收录流水、开放数据的结构化目录彼此独立。</section>
</div>
<script>
(function(){{
  function isNight(){{return document.cookie.split('; ').indexOf('night=1')>=0}}
  function apply(){{document.body.classList.toggle('night',isNight())}}
  apply();
  document.getElementById('themeBtn').addEventListener('click',function(){{
    document.cookie='night='+(isNight()?'0':'1')+';path=/;max-age=31536000';apply();
  }});
}})();
</script>
</body>
</html>
"""
    return html_text


def validate(posts: list[dict], files: dict[str, str]) -> list[str]:
    if not posts:
        raise ValueError("source/_data/posts 下没有可用文章")
    idx = files["source/posts/index.html"]
    for marker in ("SECTION 12", "技术文章", "psFilters", "psGrid"):
        if marker not in idx:
            raise ValueError(f"index.html 缺少关键内容：{marker}")
    for p in posts:
        key = f"source/posts/{p['slug']}/index.html"
        page = files[key]
        for marker in ("SECTION 12", p["title"], "article"):
            if marker not in page:
                raise ValueError(f"{key} 缺少关键内容：{marker}")
    return [f"schema={SCHEMA}", f"posts={len(posts)}",
            f"cats={len(set(p['category'] for p in posts))}",
            f"latest={max(p['date'] for p in posts)}"]


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 cyberMap /posts/ 技术文章栏目")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args()

    repo = args.repo.resolve()
    try:
        posts = load_posts(repo)
        files: dict[str, str] = {"source/posts/index.html": render_index(posts)}
        for i, p in enumerate(posts):
            prev = posts[i - 1] if i > 0 else None
            nxt = posts[i + 1] if i < len(posts) - 1 else None
            files[f"source/posts/{p['slug']}/index.html"] = render_detail(p, prev, nxt)
        checks = validate(posts, files)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1

    result = {"ok": True, "schema": SCHEMA, "stats": {"posts": len(posts)},
              "checks": checks, "outputs": sorted(files)}
    if args.check:
        print(json.dumps({**result, "check_only": True}, ensure_ascii=False, indent=2))
        return 0

    try:
        for rel, text in files.items():
            atomic_write(repo / rel, text)
            if (repo / rel).read_text(encoding="utf-8") != text:
                raise ValueError(f"回读内容与校验副本不一致：{rel}")
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"写入失败：{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1
    result["bytes"] = {Path(k).name: len(v.encode("utf-8")) for k, v in files.items()}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
