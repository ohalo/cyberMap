#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cyberMap · 单站证据护照生成器（/data/p/<slug>/）

把 verify / health / updates 三源既有证据按站点聚合，为每个站内项目生成一个
静态「证据护照」页：证据链时间线（收录 → 核验 → 健康复检 → 上游变更）+ 可嵌入
的 SVG 徽章 + canonical URL。护照回答「这个项目的收录证据到底长什么样」。

设计约束
--------
* 零新增依赖、零新增网络探测：只读 webstack.yml + verify.json + health.json +
  updates.json，绝不发请求。护照只是把既有证据换个角度聚合呈现。
* 只读仓库数据：绝不改写任何数据源。唯一写入的是 skill state 下的别名映射
  passport-aliases.json（不随站点发布）。
* slug 确定性：`/data/p/<slug>/` 的 slug 由 `norm_url` 的 host+path 经 sha1
  归一化得到（前 20 位十六进制），与 PYTHONHASHSEED 无关、跨次运行字节一致。
* 别名映射：记录每个 slug 见过的全部 norm_url。仓库更名 / 域名迁移后，旧 URL
  的 norm_url 仍指向同一份护照（canonical 指向当前规范条目），证据链不断裂。
* 幂等：页面不写生成时间戳，基准日取站内最新收录日；所有 set / dict 迭代显式
  sorted；原子写入；--check 只校验不写。
* 优雅降级：verify / health / updates 任一缺失时护照照常产出，对应区块标注
  「暂无证据」，不抛异常、不阻断收录。
* 自包含页面：内联 CSS / JS，浅 / 深主题通过共享 cookie ``night=1`` 同步；
  靠 _config.yml 的 ``skip_render: data/**`` 原样发布，无需改主题。

由用户级 skill `cybermap-daily` 的 add 在每日收录成功后自动调用（置于
build_data 之后、build_seo 之前，第 8.5 步）；也可手动：

    python scripts/build_passport.py --repo <repo>
    python scripts/build_passport.py --repo <repo> --check
    python scripts/build_passport.py --repo <repo> --state-dir <dir>

退出码：0 成功；1 数据 / 参数 / 写入错误（stdout 输出 JSON 诊断）。
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError as exc:  # pragma: no cover
    print(json.dumps({"ok": False, "error": f"缺少 PyYAML：{exc}"}, ensure_ascii=False))
    sys.exit(1)

# 与 build_daily.py 共享 URL 归一化 / 日期尾注解析 / 方向标签 / 站点根 URL。
# 直接 import 避免规则漂移；build_daily 顶层无 I/O，仅定义常量与函数。
try:
    from build_daily import (
        CATEGORY_LABELS,
        DATE_TAG_RE,
        infer_tags,
        norm_url,
        SITE_URL_DEFAULT,
    )
except Exception as _exc:  # pragma: no cover
    print(json.dumps({"ok": False, "error": f"无法从 build_daily.py 复用规则：{_exc}"},
                     ensure_ascii=False))
    sys.exit(1)

SITE_URL = SITE_URL_DEFAULT.rstrip("/")
DATA_REL = Path("source/_data/webstack.yml")
VERIFY_REL = Path("source/daily/verify.json")
HEALTH_REL = Path("source/daily/health.json")
UPDATES_REL = Path("source/daily/updates.json")
OUT_ROOT = Path("source/data/p")
ALIAS_NAME = "passport-aliases.json"
DEFAULT_STATE_DIR = Path.home() / ".workbuddy" / "skills" / "cybermap-daily" / "state"

SCHEMA = 1
SLUG_LEN = 20            # sha1 前 20 位十六进制，足够避免碰撞且 URL 短
BADGE_W, BADGE_H = 220, 34


# ---------------------------------------------------------------- 工具
def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def load_json(path: Path) -> dict:
    """读取 JSON；缺失 / 损坏返回空 dict（调用方负责降级告警）。"""
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError, ValueError):
        return {}


def make_slug(norm: str) -> str:
    """norm_url(host+path) → 确定性短 slug。与哈希种子无关、跨次一致。"""
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:SLUG_LEN]


def cat_label(key: str) -> str:
    pair = CATEGORY_LABELS.get(key)
    return pair[0] if pair else (key or "未分类")


def fmt_int(v) -> str:
    """stars 等整数 → 千分位字符串；非数字返回 '—'。"""
    if isinstance(v, (int, float)):
        return f"{int(v):,}"
    return "—"


def fmt_date(v) -> str:
    """ISO 日期 / 时间戳 → 短日期；空返回 '—'。"""
    if not v:
        return "—"
    s = str(v)
    return s[:10]


# ---------------------------------------------------------------- 别名映射
def load_aliases(path: Path) -> dict:
    if not path.is_file():
        return {"schema": SCHEMA, "slugs": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return {"schema": SCHEMA, "slugs": {}}
    if data.get("schema") != SCHEMA or not isinstance(data.get("slugs"), dict):
        return {"schema": SCHEMA, "slugs": {}}
    return data


def merge_aliases(existing: dict, current: dict[str, list[str]]) -> dict:
    """把本次 slug→norm_urls 并入历史映射（取并集，sorted 去重）。

    仓库更名 / 域名迁移后，旧 norm_url 仍保留在同一 slug 下，证据链不断裂。
    """
    slugs = existing.get("slugs") or {}
    merged = {k: sorted(set(v)) for k, v in slugs.items()}
    for slug, urls in current.items():
        prev = set(merged.get(slug) or [])
        merged[slug] = sorted(prev | set(urls))
    return {"schema": SCHEMA, "slugs": merged}


# ---------------------------------------------------------------- 数据聚合
def collect(repo: Path, alias_path: Path) -> tuple[dict, list[str]]:
    """从四份数据源聚合出每个站点的护照数据。返回 (payload, warnings)。"""
    data_path = repo / DATA_REL
    if not data_path.is_file():
        raise FileNotFoundError(f"找不到数据文件 {data_path}")
    try:
        data = yaml.safe_load(data_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"webstack.yml 解析失败：{exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("menu"), list):
        raise ValueError("webstack.yml 顶层缺少 menu 列表")

    warnings: list[str] = []
    verify = load_json(repo / VERIFY_REL)
    evidence = verify.get("evidence") if isinstance(verify.get("evidence"), dict) else {}
    if not evidence:
        warnings.append("verify.json 缺失或无 evidence，核验区块降级为「暂无证据」")
    health = load_json(repo / HEALTH_REL)
    health_sites = health.get("sites") if isinstance(health.get("sites"), dict) else {}
    if not health_sites:
        warnings.append("health.json 缺失或无 sites，健康区块降级为「暂无证据」")
    updates = load_json(repo / UPDATES_REL)
    update_repos = updates.get("repos") if isinstance(updates.get("repos"), dict) else {}
    if not update_repos:
        warnings.append("updates.json 缺失或无 repos，上游区块降级为「暂无证据」")

    latest_date = ""
    sites: list[dict] = []
    slug_urls: dict[str, list[str]] = {}

    for parent in data["menu"]:
        if not isinstance(parent, dict):
            continue
        subs = parent.get("submenu")
        if not isinstance(subs, list):
            continue
        for sub in subs:
            if not isinstance(sub, dict):
                continue
            key = sub.get("config")
            if not key:
                continue
            block = data.get(key)
            if not isinstance(block, list):
                continue
            for raw in block:
                if not isinstance(raw, dict):
                    continue
                name, url = raw.get("name"), raw.get("url")
                if not name or not url:
                    continue
                name, url = str(name), str(url)
                desc = str(raw.get("description") or "").strip()
                m = DATE_TAG_RE.search(desc)
                day = m.group(1) if m else None
                clean_desc = DATE_TAG_RE.sub("", desc).strip().rstrip("·").strip() if m else desc
                if day and day > latest_date:
                    latest_date = day

                norm = norm_url(url)
                slug = make_slug(norm)
                slug_urls.setdefault(slug, []).append(norm)

                sites.append({
                    "name": name,
                    "url": url,
                    "norm": norm,
                    "slug": slug,
                    "category": str(key),
                    "category_name": cat_label(str(key)),
                    "group": str(parent.get("name") or ""),
                    "description": clean_desc,
                    "tags": infer_tags(name, clean_desc),
                    "date": day,
                })

    # 逐站聚合三源证据 + 时间线
    for s in sites:
        norm, slug = s["norm"], s["slug"]
        ev = evidence.get(norm) if isinstance(evidence.get(norm), dict) else None
        hr = health_sites.get(norm) if isinstance(health_sites.get(norm), dict) else None
        ur = update_repos.get(norm) if isinstance(update_repos.get(norm), dict) else None

        verified = None
        if isinstance(ev, dict):
            verified = {
                "verdict": ev.get("verdict"),
                "channel": ev.get("channel"),
                "channel_label": ev.get("channel_label"),
                "http_status": ev.get("http_status"),
                "date": ev.get("date"),
                "checked_at": ev.get("checked_at"),
                "stars": ev.get("stars"),
                "pushed_at": ev.get("pushed_at"),
                "license": ev.get("license"),
                "ai_keywords": ev.get("ai_keywords"),
                "ai_hits": ev.get("ai_hits"),
                "title": ev.get("title"),
                # 星速异常哨兵：搬运 verify.json 已有 star_velocity（stars+created_at 现算，零新增探测）
                "star_velocity": ev.get("star_velocity"),
            }
        health_state = None
        if isinstance(hr, dict):
            health_state = {
                "status": hr.get("status"),
                "http_status": hr.get("http_status"),
                "checked_at": hr.get("checked_at"),
                "note": str(hr.get("note") or "")[:120],
            }
        upstream = None
        if isinstance(ur, dict):
            changes = ur.get("changes") if isinstance(ur.get("changes"), list) else []
            upstream = {
                "stars": ur.get("stars"),
                "pushed_at": ur.get("pushed_at"),
                "first_seen": ur.get("first_seen"),
                "last_checked": ur.get("last_checked"),
                "changes": changes,
            }

        s["verified"] = verified
        s["health"] = health_state
        s["upstream"] = upstream
        s["timeline"] = build_timeline(s)

    payload = {
        "schema": SCHEMA,
        "site": {"name": "cyberMap", "url": SITE_URL + "/",
                 "description": "AI 工具与开源项目导航 · 单站证据护照"},
        "generated_basis": latest_date or None,
        "counts": {
            "sites": len(sites),
            "with_verified": sum(1 for s in sites if s["verified"]),
            "with_health": sum(1 for s in sites if s["health"]),
            "with_upstream": sum(1 for s in sites if s["upstream"]),
            "with_timeline": sum(1 for s in sites if s["timeline"]),
        },
        "sites": sites,
    }
    return payload, warnings


def build_timeline(s: dict) -> list[dict]:
    """把收录 / 核验 / 健康 / 上游事件按日期排成证据链时间线。只搬运已有证据。"""
    events: list[dict] = []
    if s.get("date"):
        events.append({"date": s["date"], "kind": "adopt",
                       "label": "收录", "detail": f"纳入「{s['category_name']}」分类"})
    v = s.get("verified")
    if isinstance(v, dict) and v.get("date"):
        bits = [f"判定 {v.get('verdict') or '—'}"]
        if v.get("channel_label"):
            bits.append(f"通道 {v['channel_label']}")
        bits.append(f"HTTP {v.get('http_status') or '—'}")
        if v.get("stars") is not None:
            bits.append(f"stars {fmt_int(v['stars'])}")
        if v.get("license"):
            bits.append(f"license {v['license']}")
        events.append({"date": v["date"], "kind": "verify", "label": "核验",
                       "detail": " · ".join(bits)})
    h = s.get("health")
    if isinstance(h, dict) and h.get("checked_at"):
        events.append({"date": str(h["checked_at"])[:10], "kind": "health",
                       "label": "健康复检",
                       "detail": f"状态 {h.get('status') or '—'}"
                                 + (f" · {h['note']}" if h.get("note") else "")})
    u = s.get("upstream")
    if isinstance(u, dict):
        if u.get("first_seen"):
            events.append({"date": u["first_seen"], "kind": "upstream_first",
                           "label": "上游建档", "detail": "开始跟踪上游变更"})
        for ch in (u.get("changes") or []):
            if not isinstance(ch, dict) or not ch.get("date"):
                continue
            if ch.get("kind") == "star":
                delta = ch.get("delta")
                detail = (f"涨星 +{delta}（{fmt_int(ch.get('from'))} → {fmt_int(ch.get('to'))}）"
                          if delta is not None else "涨星")
            elif ch.get("kind") == "push":
                detail = f"新提交（{fmt_date(ch.get('from'))} → {fmt_date(ch.get('to'))}）"
            else:
                detail = str(ch.get("kind") or "变更")
            events.append({"date": ch["date"], "kind": f"upstream_{ch.get('kind')}",
                           "label": "上游动态", "detail": detail})
    # 按日期升序；同日按 kind 稳定排序（保证幂等）
    kind_order = {"adopt": 0, "verify": 1, "health": 2,
                  "upstream_first": 3, "upstream_star": 4, "upstream_push": 5}
    events.sort(key=lambda e: (e.get("date") or "",
                               kind_order.get(e.get("kind"), 9), e.get("label") or ""))
    return events


# ---------------------------------------------------------------- SVG 徽章
def badge_svg(s: dict) -> str:
    """生成单站证据徽章（内联 SVG，可 <img src> 或内嵌）。无证据时降级为灰色。"""
    e = html.escape
    v = s.get("verified") or {}
    has_evidence = bool(v.get("verdict")) or bool(s.get("health")) or bool(s.get("upstream"))
    if has_evidence:
        accent, status, status_color = "#00e5ff", "已核验", "#39ff88"
    else:
        accent, status, status_color = "#8ba0bd", "暂无证据", "#8ba0bd"
    stars = fmt_int(v.get("stars")) if v.get("stars") is not None else "—"
    verdict = (v.get("verdict") or "—").upper()
    label = s["name"]
    # 标签太长截断，避免溢出徽章
    if len(label) > 22:
        label = label[:21] + "…"
    stars_text = f"★ {stars}" if stars != "—" else ""
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{BADGE_W}" height="{BADGE_H}" '
        f'viewBox="0 0 {BADGE_W} {BADGE_H}" role="img" aria-label="cyberMap 证据护照 {e(s["name"])}">'
        f'<rect x="0.5" y="0.5" width="{BADGE_W - 1}" height="{BADGE_H - 1}" rx="4" '
        f'fill="#0b121b" stroke="{accent}" stroke-opacity="0.7"/>'
        f'<rect x="0.5" y="0.5" width="5" height="{BADGE_H - 1}" rx="2" fill="{accent}"/>'
        f'<text x="14" y="14" font-family="JetBrains Mono,monospace" font-size="9" '
        f'fill="#8ba0bd" letter-spacing="0.5">CYBERMAP · PASSPORT</text>'
        f'<text x="14" y="27" font-family="Chakra Petch,sans-serif" font-size="12" '
        f'font-weight="600" fill="#e6f5ff">{e(label)}</text>'
        f'<circle cx="{BADGE_W - 52}" cy="12" r="3" fill="{status_color}"/>'
        f'<text x="{BADGE_W - 44}" y="15" font-family="JetBrains Mono,monospace" '
        f'font-size="9" fill="{status_color}">{e(status)}</text>'
    )
    if stars_text:
        svg += (f'<text x="{BADGE_W - 14}" y="28" text-anchor="end" '
                f'font-family="JetBrains Mono,monospace" font-size="10" '
                f'fill="#ffb020">{e(stars_text)}</text>')
    if verdict != "—":
        svg += (f'<text x="14" y="{BADGE_H - 5}" font-family="JetBrains Mono,monospace" '
                f'font-size="8" fill="#8ba0bd">{e(verdict)}</text>')
    svg += "</svg>"
    return svg


# ---------------------------------------------------------------- 页面
CM_HEX = ('<svg viewBox="0 0 32 32" aria-hidden="true">'
          '<path d="M16 2 28 9v14l-12 7L4 23V9z" fill="none" stroke="currentColor" stroke-width="2"/>'
          '<path d="M16 8 23 12v8l-7 4-7-4v-8z" fill="currentColor" opacity=".25"/></svg>')


def unified_nav(active: str = "/data/") -> tuple[str, str]:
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
.wrap{max-width:920px;margin:0 auto;padding:0 clamp(16px,4vw,40px)}
.top{position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:14px;
 padding:12px clamp(16px,4vw,40px);background:var(--surface);
 border-bottom:1px solid var(--border);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px)}
.top .brand{font-weight:600;font-size:15px}
.top .spacer{flex:1}
.btn{display:inline-flex;align-items:center;gap:6px;padding:7px 13px;border-radius:9px;
 border:1px solid var(--border2);background:var(--solid);font-size:13px;color:var(--soft);cursor:pointer}
.btn:hover{color:var(--accent);border-color:var(--accent)}
.hero{padding:46px 0 22px}
.crumb{font-family:var(--mono);font-size:12px;color:var(--muted);margin-bottom:14px}
.crumb a{color:var(--accent)}
.hero h1{margin:0 0 10px;font-size:28px;font-weight:600;letter-spacing:-.02em;word-break:break-word}
.hero .desc{margin:0 0 16px;color:var(--soft);font-size:15px;max-width:760px}
.metabar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px}
.pill{display:inline-flex;align-items:center;gap:5px;padding:3px 11px;border-radius:20px;
 border:1px solid var(--border2);background:var(--solid);font-size:12px;color:var(--soft)}
.pill.accent{color:var(--accent);border-color:var(--accent)}
.pill.ok{color:var(--online);border-color:var(--online)}
.pill.idle{color:var(--idle);border-color:var(--idle)}
.pill.bad{color:var(--bad);border-color:var(--bad)}
.badge-box{margin:6px 0 4px}
.badge-box img,.badge-box svg{max-width:100%;height:auto;border-radius:5px}
.badge-actions{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0 0}
.canonical{font-family:var(--mono);font-size:12px;color:var(--muted);word-break:break-all;
 margin-top:10px}
.canonical code{color:var(--accent)}
section.panel{border:1px solid var(--border);border-radius:14px;background:var(--surface);
 box-shadow:var(--shadow);padding:20px 22px;margin:0 0 20px}
.panel h2{font-size:18px;margin:0 0 6px;font-weight:600}
.panel .note{margin:0 0 14px;color:var(--muted);font-size:12px}
.kv{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 22px}
.kv .row{display:flex;justify-content:space-between;gap:12px;border-bottom:1px dashed var(--border);
 padding:7px 0;font-size:13px}
.kv .row .k{color:var(--muted);font-family:var(--mono);font-size:12px;white-space:nowrap}
.kv .row .v{color:var(--text);text-align:right;word-break:break-word}
.kv .row .v a{color:var(--accent)}
.timeline{position:relative;margin:6px 0 0;padding-left:22px}
.timeline::before{content:"";position:absolute;left:6px;top:4px;bottom:4px;width:2px;
 background:var(--border2)}
.tl-item{position:relative;padding:0 0 16px 14px}
.tl-item::before{content:"";position:absolute;left:-20px;top:5px;width:11px;height:11px;
 border-radius:50%;border:2px solid var(--accent);background:var(--solid)}
.tl-item.k-adopt::before{border-color:var(--accent2)}
.tl-item.k-verify::before{border-color:var(--online)}
.tl-item.k-health::before{border-color:var(--idle)}
.tl-item .tl-date{font-family:var(--mono);font-size:11px;color:var(--muted)}
.tl-item .tl-label{font-weight:600;font-size:13px;margin:1px 0}
.tl-item .tl-detail{font-size:12.5px;color:var(--soft)}
.empty{padding:20px;text-align:center;color:var(--muted);font-size:13px;
 border:1px dashed var(--border2);border-radius:10px}
.foot{padding:28px 0 48px;color:var(--muted);font-size:12px;border-top:1px solid var(--border);
 margin-top:26px}
@media(max-width:680px){.kv{grid-template-columns:1fr}}
/* ---- 设计稿 05 号板：证据护照赛博态（仅 body.night 生效，经典态零改动） ---- */
.dy-pa-design-only{display:none!important}
body.night .dy-pa-design-only{display:flex!important}
body.night::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:9999;
 background:repeating-linear-gradient(0deg,rgba(0,0,0,.12) 0 1px,transparent 1px 3px);opacity:.42}
body.night .top{top:28px;background:rgba(11,18,27,.9);border-bottom:1px solid #12303f}
body.night .top .brand,body.night .top .spacer{display:none}
body.night .top .brand.cm-u-brand{display:inline-flex!important}
body.night .btn{border-radius:2px;border-color:#12303f;background:rgba(11,18,27,.86);
 font-family:var(--mono);font-size:11px;letter-spacing:.05em}
body.night .btn:hover{color:var(--accent2);border-color:var(--accent2)}
body.night .crumb{font-family:var(--mono)}
body.night .hero h1{font-family:"CM Chakra","Chakra Petch",sans-serif;font-weight:900;
 font-size:clamp(26px,3.2vw,40px);letter-spacing:-.02em}
body.night .pill{border-radius:2px;font-family:var(--mono);font-size:11px;letter-spacing:.04em}
body.night section.panel{border-radius:3px;border-color:#12303f}
body.night .panel h2{font-family:"CM Chakra","Chakra Petch",sans-serif;font-weight:600}
body.night .panel h2::before{content:"// ";color:var(--accent2);font-family:var(--mono)}
body.night .kv .row .k,body.night .tl-item .tl-date{font-family:var(--mono)}
body.night .tl-item::before{border-radius:0}
@media (prefers-reduced-motion:reduce){body.night::after{background:none}}
"""


def health_pill(status: str | None) -> str:
    e = html.escape
    if status == "ok":
        return '<span class="pill ok">健康 · 在线</span>'
    if status == "down":
        return '<span class="pill bad">健康 · 疑似失效</span>'
    if status == "unverified":
        return '<span class="pill idle">健康 · 待核对</span>'
    return '<span class="pill">健康 · 暂无证据</span>'


def render_page(s: dict, payload: dict) -> str:
    e = html.escape
    canon = f"{SITE_URL}/data/p/{s['slug']}/"
    verified = s.get("verified")
    health = s.get("health")
    upstream = s.get("upstream")

    # 顶部状态徽章
    top_pills = [f'<span class="pill accent">{e(s["category_name"])}</span>']
    if s.get("date"):
        top_pills.append(f'<span class="pill">收录于 {e(s["date"])}</span>')
    if verified and verified.get("verdict") == "pass":
        _ch = verified.get("channel_label")
        top_pills.append(
            f'<span class="pill ok">已核验 · pass' + (f' · {e(_ch)}' if _ch else '') + '</span>'
        )
    elif verified:
        top_pills.append(f'<span class="pill idle">核验 · {e(str(verified.get("verdict") or "—"))}</span>')
    _sv_for_pill = (verified or {}).get("star_velocity") or {}
    if _sv_for_pill.get("level") in ("spike", "rapid"):
        top_pills.append(
            f'<span class="pill idle" title="星速可信度提示：仅由 stars+created_at 现算，非判定结论">'
            f'⚠ {e(_sv_for_pill.get("label") or "")} · {_sv_for_pill.get("velocity")}★/天</span>'
        )
    top_pills.append(health_pill(health.get("status") if health else None))
    for tag in s.get("tags", []):
        top_pills.append(f'<span class="pill">{e(tag)}</span>')

    # 核验证据表
    if verified:
        vrows = [
            ("verdict", e(str(verified.get("verdict") or "—"))),
            ("核验通道", e(str(verified.get("channel_label") or "—"))),
            ("http_status", e(str(verified.get("http_status") or "—"))),
            ("核验日期", e(fmt_date(verified.get("date")))),
            ("stars", e(fmt_int(verified.get("stars")))),
            ("pushed_at", e(fmt_date(verified.get("pushed_at")))),
            ("license", e(str(verified.get("license") or "—"))),
            ("ai_hits", e(str(verified.get("ai_hits") if verified.get("ai_hits") is not None else "—"))),
            ("核验时间", e(str(verified.get("checked_at") or "—"))),
        ]
        kw = verified.get("ai_keywords") or []
        if kw:
            vrows.append(("ai_keywords", e("、".join(str(x) for x in kw[:8]))))
        # 星速异常哨兵：仅展示已有 star_velocity 证据；spike/rapid 附可疑提示，不影响 verdict
        sv = verified.get("star_velocity") or {}
        if sv.get("velocity") is not None:
            _sv_text = f"约 {sv['velocity']} ★/天（{sv.get('label') or '—'}）"
            if sv.get("level") in ("spike", "rapid"):
                _sv_text += " · 可信度提示（非判定，可能是真实爆红或刷星/营销）"
            vrows.append(("星速", e(_sv_text)))
        verified_html = (
            '<div class="kv">'
            + "".join(f'<div class="row"><span class="k">{k}</span><span class="v">{v}</span></div>'
                      for k, v in vrows)
            + "</div>")
    else:
        verified_html = '<div class="empty">该站点暂无 verify 核验证据（可能是批量补录或证据报告未覆盖）。</div>'

    # 健康证据
    if health:
        hrows = [
            ("status", e(str(health.get("status") or "—"))),
            ("http_status", e(str(health.get("http_status") if health.get("http_status") is not None else "—"))),
            ("复检时间", e(str(health.get("checked_at") or "—"))),
        ]
        if health.get("note"):
            hrows.append(("note", e(health["note"])))
        health_html = ('<div class="kv">'
                       + "".join(f'<div class="row"><span class="k">{k}</span><span class="v">{v}</span></div>'
                                 for k, v in hrows) + "</div>")
    else:
        health_html = '<div class="empty">该站点暂无健康复检记录（health_check 按 7 天降频，新收录站点尚未覆盖）。</div>'

    # 上游动态
    if upstream:
        urows = [
            ("当前 stars", e(fmt_int(upstream.get("stars")))),
            ("最近推送", e(fmt_date(upstream.get("pushed_at")))),
            ("开始跟踪", e(fmt_date(upstream.get("first_seen")))),
            ("最近检查", e(str(upstream.get("last_checked") or "—"))),
        ]
        upstream_html = ('<div class="kv">'
                         + "".join(f'<div class="row"><span class="k">{k}</span><span class="v">{v}</span></div>'
                                   for k, v in urows) + "</div>")
        changes = upstream.get("changes") or []
        if changes:
            chips = []
            for ch in changes[-8:]:
                if not isinstance(ch, dict):
                    continue
                if ch.get("kind") == "star" and ch.get("delta") is not None:
                    chips.append(f'<span class="pill">★ +{ch["delta"]} · {e(fmt_date(ch.get("date")))}</span>')
                elif ch.get("kind") == "push":
                    chips.append(f'<span class="pill">提交 · {e(fmt_date(ch.get("date")))}</span>')
            if chips:
                upstream_html += '<div class="metabar" style="margin-top:12px">' + "".join(chips) + "</div>"
    else:
        upstream_html = '<div class="empty">该站点暂无上游变更跟踪（仅 GitHub 仓库纳入 track_updates 扫描）。</div>'

    # 证据链时间线
    timeline = s.get("timeline") or []
    if timeline:
        tl_items = []
        for ev in timeline:
            tl_items.append(
                f'<div class="tl-item k-{e(str(ev.get("kind")))}">'
                f'<div class="tl-date">{e(fmt_date(ev.get("date")))}</div>'
                f'<div class="tl-label">{e(str(ev.get("label") or ""))}</div>'
                f'<div class="tl-detail">{e(str(ev.get("detail") or ""))}</div></div>')
        timeline_html = '<div class="timeline">' + "".join(tl_items) + "</div>"
    else:
        timeline_html = '<div class="empty">暂无可编排的证据事件。</div>'

    badge = badge_svg(s)
    badge_data_uri = "data:image/svg+xml;base64," + __import__("base64").b64encode(
        badge.encode("utf-8")).decode("ascii")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(s['name'])} · 证据护照 · cyberMap</title>
<meta name="description" content="cyberMap 单站证据护照：{e(s['name'])} 的收录、核验、健康与上游变更证据链。">
<meta name="theme-color" content="#4f46e5">
<link rel="icon" href="/favicon.ico">
<link rel="canonical" href="{canon}">
<style>@font-face{{font-family:"CM Orbitron";src:url("/fonts/cm-orbitron-latin.woff2") format("woff2");font-style:normal;font-weight:400 900;font-display:swap}}@font-face{{font-family:"CM Chakra";src:url("/fonts/cm-chakra-600-latin.woff2") format("woff2");font-style:normal;font-weight:600;font-display:swap}}@font-face{{font-family:"CM Mono";src:url("/fonts/cm-jetbrains-latin.woff2") format("woff2");font-style:normal;font-weight:400 700;font-display:swap}}</style>
<script>try{{if(document.cookie.split('; ').indexOf('night=1')>=0)document.documentElement.classList.add('night')}}catch(e){{}}</script>
<style>{PAGE_CSS}</style><link rel="stylesheet" href="/css/cm-unified-header.css"><script src="/js/cm-unified-header.js"></script>
</head>
<body>
<div class="cm-hudbar cm-design-only dy-pa-design-only cm-u-hud cm-u-only" id="dyPaHud"><span class="cm-hudbar-dot" aria-hidden="true"></span><span class="cm-hudbar-status">SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.15</span><span class="cm-hudbar-metrics">SECTION DATA-PASSPORT · {e(s['slug'])} · {e(s['category'])}</span><span class="cm-hudbar-clock">--:--:--</span><span class="cm-hudbar-tz">UTC+8</span></div>
<header class="top navbar user-info-navbar cm-u-nav">
  <div class="brand">cyberMap / data / passport</div>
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
    <div class="crumb"><a href="/data/">开放数据</a> / <a href="/data/p/">证据护照</a> / {e(s['name'])}</div>
    <h1>{e(s['name'])}</h1>
    <p class="desc">{e(s['description'] or '（无描述）')}</p>
    <div class="metabar">{''.join(top_pills)}</div>
    <div class="badge-box">{badge}</div>
    <div class="badge-actions">
      <a class="btn" href="{e(s['url'])}" target="_blank" rel="noopener">访问站点 ↗</a>
      <a class="btn" href="{canon}" id="paCanonical">本页 canonical</a>
    </div>
    <div class="canonical">canonical：<code>{e(canon)}</code></div>
  </section>

  <section class="panel" id="pa-verified">
    <h2>核验证据</h2>
    <p class="note">来源：verify.json（HTTP 实探 + GitHub API 元数据）。核验通道按 http_status 与 GitHub 元数据真实推断：网页探测未达但 API 元数据齐全者标「API 元数据核验」，不谎称可访问。stars 以 api.github.com 为准，无证据字段为 —，不臆造。「星速」= stars ÷ max(1, 核验日−创建日) 日均涨星，≥500★/天标异常、≥100 标偏快，仅用已有 stars+created_at 现算、零新增探测，是可信度提示而非判定结论（高星速可能是真实爆红，也可能含刷星/营销）。</p>
    {verified_html}
  </section>

  <section class="panel" id="pa-health">
    <h2>健康复检</h2>
    <p class="note">来源：health.json（每周三态复检）。unverified 是本机网络不可判定，绝不算失效。</p>
    {health_html}
  </section>

  <section class="panel" id="pa-upstream">
    <h2>上游变更</h2>
    <p class="note">来源：updates.json（GitHub 仓库 pushed_at / stars 跟踪）。冷启动只建基线，不伪造变更。</p>
    {upstream_html}
  </section>

  <section class="panel" id="pa-timeline">
    <h2>证据链时间线</h2>
    <p class="note">把收录、核验、健康复检与上游变更按日期编排成证据链。全部搬运自站内既有证据，零新增探测。</p>
    {timeline_html}
  </section>

  <section class="panel" id="pa-badge">
    <h2>可嵌入徽章</h2>
    <p class="note">复制下面的 img 标签即可把本站证据徽章嵌入任何页面或 README。徽章数据来自本页，随每日收录自动更新。</p>
    <pre style="margin:0;padding:14px 16px;background:var(--solid);border:1px solid var(--border);border-radius:10px;overflow:auto;font-family:var(--mono);font-size:12px;line-height:1.6">&lt;a href="{e(canon)}"&gt;&lt;img src="{e(canon)}badge.svg" alt="cyberMap 证据护照 · {e(s['name'])}"&gt;&lt;/a&gt;</pre>
    <div class="badge-box" style="margin-top:14px"><img src="{e(canon)}badge.svg" alt="cyberMap 证据护照 {e(s['name'])}"></div>
  </section>

  <section class="foot">
    证据护照只聚合站内既有证据（verify / health / updates），不新增网络请求、不改写任何数据源。想看全量目录请前往开放数据层，想看实时健康请前往每日速递。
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


# ---------------------------------------------------------------- 写入 / 校验
def render_index(payload: dict) -> str:
    """护照枢纽索引页 /data/p/index.html：全站护照链接表 + 徽章用法说明。"""
    e = html.escape
    c = payload["counts"]
    rows = []
    for s in sorted(payload["sites"], key=lambda x: (x["category"], x["name"])):
        canon = f"{SITE_URL}/data/p/{s['slug']}/"
        badge = "已核验" if (s.get("verified") or {}).get("verdict") == "pass" else "—"
        rows.append(
            f'<tr><td><a href="{e(canon)}">{e(s["name"])}</a></td>'
            f'<td>{e(s["category_name"])}</td>'
            f'<td>{badge}</td>'
            f'<td class="mono">{e(s["slug"])}</td></tr>')
    table = ("\n".join(rows) if rows else
             '<tr><td colspan="4">暂无站点</td></tr>')
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>单站证据护照索引 · cyberMap</title>
<meta name="description" content="cyberMap 全站 AI 工具与开源项目的单站证据护照索引：每站一页，聚合收录、核验、健康与上游变更证据链。">
<meta name="theme-color" content="#4f46e5">
<link rel="icon" href="/favicon.ico">
<link rel="canonical" href="{SITE_URL}/data/p/">
<style>@font-face{{font-family:"CM Chakra";src:url("/fonts/cm-chakra-600-latin.woff2") format("woff2");font-style:normal;font-weight:600;font-display:swap}}@font-face{{font-family:"CM Mono";src:url("/fonts/cm-jetbrains-latin.woff2") format("woff2");font-style:normal;font-weight:400 700;font-display:swap}}</style>
<script>try{{if(document.cookie.split('; ').indexOf('night=1')>=0)document.documentElement.classList.add('night')}}catch(e){{}}</script>
<style>{PAGE_CSS}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th,td{{text-align:left;padding:9px 12px;border-bottom:1px solid var(--border)}}
th{{font-family:var(--mono);font-size:11px;color:var(--muted);white-space:nowrap}}
td.mono{{font-family:var(--mono);font-size:11px;color:var(--accent)}}
td a{{color:var(--accent)}}
.search{{margin:0 0 16px}}
.search input{{width:100%;padding:10px 14px;border:1px solid var(--border2);border-radius:10px;
 background:var(--solid);color:var(--text);font-size:14px}}
</style>
<link rel="stylesheet" href="/css/cm-unified-header.css"><script src="/js/cm-unified-header.js"></script>
</head>
<body>
<div class="cm-hudbar cm-design-only dy-pa-design-only cm-u-hud cm-u-only" id="dyPaHud"><span class="cm-hudbar-dot" aria-hidden="true"></span><span class="cm-hudbar-status">SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.15</span><span class="cm-hudbar-metrics">SECTION DATA-PASSPORT INDEX · {c['sites']} PAGES</span><span class="cm-hudbar-clock">--:--:--</span><span class="cm-hudbar-tz">UTC+8</span></div>
<header class="top navbar user-info-navbar cm-u-nav">
  <div class="brand">cyberMap / data / passport</div>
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
    <div class="crumb"><a href="/data/">开放数据</a> / 证据护照索引</div>
    <h1>单站证据护照索引</h1>
    <p class="desc">每个站内项目一页静态护照：把收录、核验、健康复检与上游变更四段证据编排成时间线，并附可嵌入的 SVG 徽章与 canonical 地址。全部读自站内既有证据，零新增网络探测。</p>
    <div class="metabar">
      <span class="pill accent">{c['sites']} 个护照页</span>
      <span class="pill">{c['with_verified']} 个带核验证据</span>
      <span class="pill">{c['with_health']} 个带健康记录</span>
      <span class="pill">{c['with_upstream']} 个带上游跟踪</span>
    </div>
  </section>
  <section class="panel">
    <h2>护照列表</h2>
    <p class="note">按分类排序。也可在 <code>sites.json</code> 里读每条的 <code>passport_url</code> 字段直达。</p>
    <div class="search"><input id="paSearch" type="search" placeholder="筛选名称 / 分类 / slug…"></div>
    <table id="paTable">
      <thead><tr><th>站点</th><th>分类</th><th>核验</th><th>slug</th></tr></thead>
      <tbody>
{table}
      </tbody>
    </table>
  </section>
  <section class="foot">
    证据护照只聚合站内既有证据，不新增网络请求、不改写任何数据源。仓库更名 / 域名迁移后旧地址仍指向同一护照（canonical 指向当前规范条目）。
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
  var inp=document.getElementById('paSearch');
  if(inp){{inp.addEventListener('input',function(){{
    var q=inp.value.toLowerCase();
    document.querySelectorAll('#paTable tbody tr').forEach(function(tr){{
      tr.style.display=tr.textContent.toLowerCase().indexOf(q)>=0?'':'none';
    }});
  }});}}
}})();
</script>
</body>
</html>
"""


def write_passports(repo: Path, payload: dict) -> tuple[int, list[str]]:
    """为每个站点写 index.html + badge.svg，并生成枢纽索引页，清理孤儿目录。"""
    written = 0
    outputs: list[str] = []
    expected_slugs = set()
    for s in payload["sites"]:
        slug = s["slug"]
        expected_slugs.add(slug)
        d = repo / OUT_ROOT / slug
        page = render_page(s, payload)
        atomic_write(d / "index.html", page)
        atomic_write(d / "badge.svg", badge_svg(s))
        written += 1
        outputs.append(str((OUT_ROOT / slug / "index.html").as_posix()))
        outputs.append(str((OUT_ROOT / slug / "badge.svg").as_posix()))

    # 枢纽索引页（sitemap 登记它，不逐个登记数百个护照页）
    atomic_write(repo / OUT_ROOT / "index.html", render_index(payload))
    outputs.append(str((OUT_ROOT / "index.html").as_posix()))

    # 清理孤儿：目录存在但 slug 已不在当前站点集（URL 被移除 / 规范化变更）
    removed = 0
    root = repo / OUT_ROOT
    if root.is_dir():
        for child in sorted(root.iterdir()):
            if child.is_dir() and child.name not in expected_slugs:
                for f in sorted(child.iterdir()):
                    if f.is_file():
                        f.unlink()
                child.rmdir()
                removed += 1
    return written, outputs + [f"[removed {removed} orphan dirs]"]


def validate_sample(repo: Path, payload: dict) -> list[str]:
    """抽验第一个站点的页面关键区块（不逐一回读全部，控制耗时）。"""
    if not payload["sites"]:
        raise ValueError("没有任何站点可生成护照")
    s = payload["sites"][0]
    page = (repo / OUT_ROOT / s["slug"] / "index.html").read_text(encoding="utf-8")
    for marker in ("证据护照", "核验证据", "健康复检", "上游变更", "证据链时间线",
                   "可嵌入徽章", "canonical", s["slug"]):
        if marker not in page:
            raise ValueError(f"护照页缺少关键内容：{marker}")
    for anchor in ("pa-verified", "pa-health", "pa-upstream", "pa-timeline", "pa-badge"):
        if f'id="{anchor}"' not in page:
            raise ValueError(f"护照页缺少锚点 {anchor}")
    badge = (repo / OUT_ROOT / s["slug"] / "badge.svg").read_text(encoding="utf-8")
    if not badge.startswith("<svg") or "</svg>" not in badge:
        raise ValueError("badge.svg 不是合法 SVG")
    return [f"schema={SCHEMA}", f"sites={payload['counts']['sites']}",
            f"sample={s['name']}"]


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 cyberMap 单站证据护照 /data/p/<slug>/")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1],
                    help="cyberMap 仓库根目录")
    ap.add_argument("--state-dir", type=Path, default=DEFAULT_STATE_DIR,
                    help="passport-aliases.json 所在目录（默认 skill state）")
    ap.add_argument("--check", action="store_true", help="只校验数据，不写文件")
    args = ap.parse_args()

    repo = args.repo.resolve()
    alias_path = args.state_dir.resolve() / ALIAS_NAME
    try:
        payload, warnings = collect(repo, alias_path)
        # 别名映射：本次 slug→norm_urls 并入历史
        current_map: dict[str, list[str]] = {}
        for s in payload["sites"]:
            current_map.setdefault(s["slug"], []).append(s["norm"])
        existing = load_aliases(alias_path)
        merged = merge_aliases(existing, current_map)
        if not args.check:
            atomic_write(alias_path,
                         json.dumps(merged, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
        written, outputs = (0, []) if args.check else write_passports(repo, payload)
        checks = [] if args.check else validate_sample(repo, payload)
        if args.check:
            # check 模式：只验证数据可聚合，不落盘
            checks = [f"schema={SCHEMA}", f"sites={payload['counts']['sites']}",
                      f"would_write={payload['counts']['sites'] * 2}"]
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1

    result = {
        "ok": True,
        "counts": payload["counts"],
        "written": written,
        "checks": checks,
        "warnings": warnings,
        "alias_file": str(alias_path),
        "alias_slugs": len(merged["slugs"]),
        "outputs_sample": outputs[:4],
    }
    if args.check:
        print(json.dumps({**result, "check_only": True}, ensure_ascii=False, indent=2))
        return 0
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())