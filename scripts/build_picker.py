#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cyberMap · AI 工具选型罗盘生成器（/picker/）

把全站导航从「有什么」升级为「我该用哪个」：4 步问答（部署方式 / 用途方向 /
运行平台 / 预算门槛）→ 从站内已有 313 条项目中给出 2-4 个候选，每个候选都写
明「为什么适合你」——理由全部来自站内既有字段（分类、方向标签、验证证据、
健康态、收录日期、上游雷达），不臆造功能、不新增探测。

设计约束（与 build_compare.py / build_recipes.py 同口径）
------------------------------------------------------
* 零新增依赖、零新增网络探测：只读 webstack.yml + verify.json + health.json
  + updates.json，全部通过 build_data.collect / build_compare.load_radar 复用。
* 排序在构建期完成：把 450 种问答组合的结果预先算好嵌进页面，前端只做查表
  与渲染；用户改答案不会产生任何请求。
* 只读数据源：绝不改写 webstack.yml 及任何 daily/data 产物。
* 幂等：产物不写生成时间戳（日期基准取站内最新收录日），同样输入字节一致；
  原子写入；--check 只校验。
* 优雅降级：updates.json / 健康数据缺失时对应加分项自动失效，不阻断产出。
* 赛博态遵循设计稿 05 号板（仅 body.night 生效，经典态零改动），
  顶栏接 /css/cm-unified-header.css 的 cm-u-* 契约。
* 靠 _config.yml 的 ``skip_render: picker/**`` 原样发布，不改主题。

由用户级 skill `cybermap-daily` 的 add 在每日收录成功后自动调用（置于
build_compare 之后）；也可手动：

    python scripts/build_picker.py --repo <repo>
    python scripts/build_picker.py --repo <repo> --check

退出码：0 成功；1 数据/参数/写入错误（stdout 输出 JSON 诊断）。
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

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

try:
    from build_data import collect as collect_sites
    from build_compare import load_radar
    from build_daily import SITE_URL_DEFAULT, norm_url
except Exception as exc:  # pragma: no cover
    print(json.dumps({"ok": False, "error": f"无法复用站内生成器规则：{exc}"},
                     ensure_ascii=False))
    sys.exit(1)

SITE_URL = SITE_URL_DEFAULT.rstrip("/")
OUT_REL = Path("source/picker/index.html")
SCHEMA = 1
MAX_PICKS = 4

# 四道问答的选项；key 用于组合索引，label 用于页面展示。
DEPLOYMENTS = [("any", "不限"), ("local", "本地 / 自托管"), ("cloud", "在线 / SaaS")]
PURPOSES = [
    ("any", "不限方向"), ("chat", "对话与搜索"), ("image", "图像与设计"),
    ("video", "视频与音频"), ("code", "编程与开发"), ("office", "办公与效率"),
    ("agent", "智能体与自动化"), ("knowledge", "知识库与 RAG"),
    ("model", "模型 / 推理训练"), ("learn", "教程与资源"),
]
PLATFORMS = [("any", "不限平台"), ("macos", "macOS"), ("windows", "Windows"),
             ("linux", "Linux"), ("web", "网页 / 移动端")]
BUDGETS = [("any", "不限"), ("free", "开源免费"), ("freemium", "有免费额度")]

# 用途 → 站内分类 + 方向标签；只做保守映射，拿不准留给「不限方向」。
PURPOSE_MAP = {
    "chat": ({"aiChat"}, set()),
    "image": ({"aiImage"}, {"视频图像"}),
    "video": ({"aiVideo"}, {"视频图像", "语音"}),
    "code": ({"aiCode"}, {"代码开发"}),
    "office": ({"aiOffice"}, {"办公文档"}),
    "agent": ({"aiAgent", "agentFrameworks"}, {"多智能体", "MCP", "技能生态"}),
    "knowledge": ({"ragKnowledge"}, {"RAG 检索", "记忆"}),
    "model": ({"GPTModels", "aiFrameworks", "githubGPT"}, {"推理引擎", "训练微调"}),
    "learn": ({"studyGPT", "techBlog", "aiNav", "likeGPT"}, {"教育课堂"}),
}

LOCAL_RE = re.compile(r"local|本地|自托管|self.?host|offline|离线|desktop|桌面|"
                      r"on.?device|端侧|ollama|ggml|llama|metal", re.I)
CLOUD_RE = re.compile(r"saas|云端|在线|hosted|browser|浏览器|网页|web\s?ui|platform|平台", re.I)
PLATFORM_RE = {
    "macos": re.compile(r"macos|mac\s?os|apple\s?silicon|\bmac\b|darwin|metal", re.I),
    "windows": re.compile(r"windows|win32|win\s?版|\.exe|powershell", re.I),
    "linux": re.compile(r"linux|ubuntu|debian|docker|kubernetes|terminal|\bcli\b", re.I),
    "web": re.compile(r"网页|浏览器|在线|移动端|iphone|\bios\b|android|web\s?ui|saas", re.I),
}
FREE_RE = re.compile(r"开源|免费|free|mit|apache|open\s?source|\bmit\b", re.I)

CM_HEX = ('<svg viewBox="0 0 32 32" aria-hidden="true">'
          '<path d="M16 2 28 9v14l-12 7L4 23V9z" fill="none" stroke="currentColor" stroke-width="2"/>'
          '<path d="M16 8 23 12v8l-7 4-7-4v-8z" fill="currentColor" opacity=".25"/></svg>')


# ---------------------------------------------------------------- 数据准备
def parse_day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def prepare(sites: list[dict], recent: dict) -> tuple[list[dict], date | None]:
    """把站内站点压成排序所需的最小字段集；不做任何网络请求。"""
    days = [d for d in (parse_day(s.get("date")) for s in sites) if d]
    ref_day = max(days) if days else None
    out = []
    for s in sites:
        v = s.get("verified") or {}
        obs = recent.get(norm_url(s["url"])) or {}
        stars = v.get("stars")
        if not stars and obs.get("stars"):
            stars = obs["stars"]
        text = " ".join([s["name"], s.get("description") or "", " ".join(s.get("tags") or []),
                         s["url"]])
        out.append({
            "name": s["name"], "url": s["url"], "description": s.get("description") or "",
            "category": s["category"], "category_name": s.get("category_name") or s["category"],
            "tags": list(s.get("tags") or []), "health": s.get("health"),
            "date": parse_day(s.get("date")), "stars": stars,
            "star24": obs.get("star_delta"), "pushed": obs.get("pushed_at"),
            "local": bool(LOCAL_RE.search(text)), "cloud": bool(CLOUD_RE.search(text)),
            "github": "github.com/" in s["url"].lower(), "free": bool(FREE_RE.search(text)),
            "platforms": [k for k, rx in PLATFORM_RE.items() if rx.search(text)],
        })
    return out, ref_day


def score(site: dict, answers: dict, ref_day: date | None,
          relaxed: bool = False) -> tuple[int, list[str]]:
    """按问答计算分数与理由；理由只引用站点既有字段，不臆造能力。"""
    deploy, purpose, platform, budget = (answers["d"], answers["p"],
                                         answers["l"], answers["b"])
    pts = 0
    reasons: list[str] = []
    if relaxed:
        reasons.append("该条件下精确匹配不足，以下为站内综合备选")

    if purpose == "any":
        pts += 1
    else:
        cats, tags = PURPOSE_MAP[purpose]
        if site["category"] in cats:
            pts += 6
            reasons.append(f"分类「{site['category_name']}」匹配你选的用途")
        hit = [t for t in site["tags"] if t in tags]
        if hit:
            pts += 3
            reasons.append("方向标签「" + hit[0] + "」命中")

    if deploy == "local":
        if site["local"]:
            pts += 4
            reasons.append("资料中有本地 / 自托管线索")
        elif site["cloud"]:
            pts -= 1
    elif deploy == "cloud":
        if site["cloud"] and not site["github"]:
            pts += 4
            reasons.append("在线服务形态，无需自行部署")
        elif site["local"]:
            pts -= 1

    if platform != "any" and platform in site["platforms"]:
        pts += 2
        label = next(v for k, v in PLATFORMS if k == platform)
        reasons.append(f"资料中出现「{label}」相关线索")

    if budget == "free":
        if site["github"] or site["free"]:
            pts += 3
            reasons.append("开源项目或资料中标注免费")
        else:
            pts -= 2

    if site["health"] == "ok":
        pts += 2
        reasons.append("站点存活复检在线")
    elif site["health"] == "down":
        pts -= 6

    if site["stars"]:
        pts += 2
        reasons.append(f"已核验，★{int(site['stars']):,}（api.github.com 实探）")
    if site["date"] and ref_day:
        delta = (ref_day - site["date"]).days
        if 0 <= delta <= 14:
            pts += 3
            reasons.append(f"{site['date'].isoformat()} 收录，属于近期新增")
        elif 0 <= delta <= 60:
            pts += 1
    pushed = parse_day(site["pushed"])
    if (site["star24"] or 0) > 0 or (pushed and ref_day and (ref_day - pushed).days <= 30):
        pts += 2
        reasons.append("上游雷达显示近期有提交或涨星")

    if not reasons:
        reasons.append("站内已收录项目，分类与验证信息见站内证据")
    return pts, reasons[:3]


def pick(candidates: list[dict], answers: dict, ref_day: date | None) -> list[dict]:
    """逐层硬过滤（够 4 个才生效），否则降级；再按分类去重选 4 个。"""
    pool = candidates
    relaxed = False

    def narrow(items: list[dict], pred) -> list[dict]:
        kept = [s for s in items if pred(s)]
        return kept if len(kept) >= MAX_PICKS else items

    purpose = answers["p"]
    if purpose != "any":
        cats, tags = PURPOSE_MAP[purpose]
        narrowed = narrow(pool, lambda s: s["category"] in cats
                          or any(t in tags for t in s["tags"]))
        relaxed = narrowed is pool and not any(
            s["category"] in cats or any(t in tags for t in s["tags"]) for s in pool)
        pool = narrowed

    if answers["b"] == "free":
        pool = narrow(pool, lambda s: s["github"] or s["free"])
    if answers["d"] == "local":
        pool = narrow(pool, lambda s: s["local"])
    elif answers["d"] == "cloud":
        pool = narrow(pool, lambda s: s["cloud"] and not s["github"])
    if answers["l"] != "any":
        platform = answers["l"]
        pool = narrow(pool, lambda s: platform in s["platforms"])

    ranked = [(score(s, answers, ref_day, relaxed), s) for s in pool]
    ranked.sort(key=lambda pair: (-pair[0][0], -(pair[1]["stars"] or 0), pair[1]["name"]))
    chosen: list[dict] = []
    seen_cats: set[str] = set()
    for (pts, reasons), s in ranked:
        if s["category"] in seen_cats:
            continue
        seen_cats.add(s["category"])
        chosen.append({"i": s["idx"], "s": pts, "r": reasons})
        if len(chosen) == MAX_PICKS:
            return chosen
    for (pts, reasons), s in ranked:
        if any(x["i"] == s["idx"] for x in chosen):
            continue
        chosen.append({"i": s["idx"], "s": pts, "r": reasons})
        if len(chosen) == MAX_PICKS:
            break
    # diversity 优先挑选，但最终按分数展示，避免卡片上的分数看起来乱序
    chosen.sort(key=lambda x: -x["s"])
    return chosen


def build_combos(sites: list[dict], ref_day: date | None) -> dict[str, list[dict]]:
    combos: dict[str, list[dict]] = {}
    for d, _ in DEPLOYMENTS:
        for p, _ in PURPOSES:
            for l, _ in PLATFORMS:
                for b, _ in BUDGETS:
                    answers = {"d": d, "p": p, "l": l, "b": b}
                    combos[f"{d}-{p}-{l}-{b}"] = pick(sites, answers, ref_day)
    return combos


# ---------------------------------------------------------------- 页面渲染
def unified_nav(active: str = "/picker/") -> tuple[str, str]:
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
.hero p{margin:0;color:var(--soft);font-size:15px;max-width:790px}
.tag{display:inline-block;padding:3px 10px;border-radius:20px;background:var(--chip);
 color:var(--accent);font-size:12px;margin-bottom:14px}
.qgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin:8px 0 26px}
fieldset{border:1px solid var(--border);border-radius:14px;background:var(--surface);
 box-shadow:var(--shadow);padding:16px 18px;margin:0;min-width:0}
legend{font-size:13px;font-weight:600;color:var(--accent);padding:0 6px}
.opts{display:flex;flex-wrap:wrap;gap:8px}
.opts label{display:inline-flex;align-items:center;gap:5px;padding:5px 10px;border:1px solid var(--border2);
 border-radius:8px;background:var(--solid);font-size:12px;color:var(--soft);cursor:pointer}
.opts label:hover,.opts label.on{border-color:var(--accent);color:var(--accent)}
.opts input{margin:0;accent-color:var(--accent)}
.result-head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;margin:28px 0 12px}
.result-head h2{font-size:19px;margin:0;font-weight:600}
.status{font-size:12px;color:var(--muted)}
.cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.pick-card{background:var(--surface);border:1px solid var(--border);border-radius:14px;
 box-shadow:var(--shadow);padding:16px 18px;min-width:0}
.pick-card h3{margin:0 0 4px;font-size:16px}
.pick-card h3 a:hover{color:var(--accent)}
.pick-card .desc{margin:0 0 10px;color:var(--soft);font-size:12px;line-height:1.55}
.meta{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:10px}
.meta span{font-size:11px;color:var(--muted);border:1px solid var(--border2);border-radius:12px;padding:1px 8px}
.meta .cat{color:var(--accent);border-color:var(--accent)}
.meta .ok{color:var(--online)}.meta .down{color:var(--down)}
.why{margin:0;color:var(--soft);font-size:12px}
.why ul{margin:2px 0 0;padding-left:18px}
.why li{margin:2px 0}
.why b{color:var(--accent);font-weight:600}
.foot{padding:30px 0 50px;color:var(--muted);font-size:12px;border-top:1px solid var(--border);margin-top:30px}
@media(max-width:720px){.qgrid,.cards{grid-template-columns:1fr}.hero{padding-top:38px}}
/* ---- 设计稿 05 号板：选型罗盘赛博态（仅 body.night 生效，经典态零改动） ---- */
.dy-pck-design-only{display:none!important}
body.night .dy-pck-design-only{display:flex!important}
body.night::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:9999;
 background:repeating-linear-gradient(0deg,rgba(0,0,0,.12) 0 1px,transparent 1px 3px);opacity:.42}
body.night .top{top:28px;background:rgba(11,18,27,.9);border-bottom:1px solid #12303f}
body.night .top .brand,body.night .top .spacer{display:none}
body.night .top .brand.cm-u-brand{display:inline-flex!important}
body.night .btn{border-radius:2px;border-color:#12303f;background:rgba(11,18,27,.86);
 font-family:"CM Mono","JetBrains Mono",monospace;font-size:11px;letter-spacing:.05em}
body.night .btn:hover{color:var(--accent2);border-color:var(--accent2)}
body.night .wrap{max-width:1180px}
body.night .tag{border-radius:2px;font-family:"CM Mono","JetBrains Mono",monospace;
 font-size:10px;letter-spacing:.1em;color:var(--accent)}
body.night .hero h1{font-family:"CM Orbitron",sans-serif;font-weight:900;
 font-size:clamp(30px,3.4vw,44px);letter-spacing:-.02em}
body.night .hero p{font-size:13px;color:var(--muted)}
body.night fieldset{border-radius:3px;border-color:#12303f}
body.night legend{font-family:"CM Mono","JetBrains Mono",monospace;font-size:11px;letter-spacing:.08em}
body.night .opts label{border-radius:2px;border-color:#12303f;background:rgba(11,18,27,.86);
 font-family:"CM Mono","JetBrains Mono",monospace;font-size:11px}
body.night .opts label.on{border-color:var(--accent2);color:var(--accent2)}
body.night .pick-card{border-radius:3px;border-color:#12303f}
body.night .pick-card h3 a{font-family:"CM Chakra","Chakra Petch",sans-serif;font-weight:600}
body.night .meta span{border-radius:2px;font-family:"CM Mono","JetBrains Mono",monospace;font-size:10px}
body.night .why{font-family:"CM Chakra","Chakra Petch",sans-serif}
@media (prefers-reduced-motion:reduce){body.night::after{background:none}}
"""


def render_card(site: dict, entry: dict, e) -> str:
    meta = [f'<span class="cat">{e(site["category_name"])}</span>']
    if site["stars"]:
        meta.append(f'<span>★{int(site["stars"]):,}</span>')
    if site["health"] == "ok":
        meta.append('<span class="ok">在线</span>')
    elif site["health"] == "down":
        meta.append('<span class="down">失效</span>')
    elif site["health"] == "unverified":
        meta.append('<span>未复检</span>')
    if site["date"]:
        meta.append(f'<span>{site["date"].isoformat()} 收录</span>')
    why = "".join(f"<li>{e(r)}</li>" for r in entry["r"])
    return f"""      <article class="pick-card" id="pick-site-{entry['i']}">
        <h3><a href="{e(site['url'])}" target="_blank" rel="noopener">{e(site['name'])}</a></h3>
        <p class="desc">{e(site['description'])}</p>
        <div class="meta">{''.join(meta)}</div>
        <div class="why"><b>为什么适合你</b><ul>{why}</ul></div>
      </article>"""


def render_html(sites: list[dict], combos: dict, stats: dict) -> str:
    e = html.escape
    groups = [("d", "部署方式", DEPLOYMENTS), ("p", "用途方向", PURPOSES),
              ("l", "运行平台", PLATFORMS), ("b", "预算门槛", BUDGETS)]
    fieldsets = []
    for n, (key, title, options) in enumerate(groups, 1):
        opts = "".join(
            f'<label><input type="radio" name="q-{key}" value="{v}"'
            + (' checked' if v == options[0][0] else '')
            + f'>{e(label)}</label>' for v, label in options)
        fieldsets.append(f"""    <fieldset id="pick-step-{n}"><legend>{n:02d} / {e(title)}</legend><div class="opts">{opts}</div></fieldset>""")

    default = combos["any-any-any-any"]
    initial = "\n".join(render_card(sites[x["i"]], x, e) for x in default)
    payload = json.dumps({"sites": [
        {"n": s["name"], "u": s["url"], "d": s["description"],
         "c": s["category_name"], "s": s["stars"], "h": s["health"],
         "t": s["date"].isoformat() if s["date"] else None}
        for s in sites], "combos": combos}, ensure_ascii=False, separators=(",", ":"))
    # 防止 JSON 字符串里出现 </script> 提前闭合脚本标签
    payload = payload.replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI 工具选型罗盘 · cyberMap</title>
<meta name="description" content="cyberMap 选型罗盘：4 步问答从全站已验证的 AI 项目中筛出适合你的 2-4 个工具，每个推荐都给出基于站内证据的理由。">
<meta name="theme-color" content="#4f46e5">
<link rel="icon" href="/favicon.ico">
<link rel="canonical" href="{SITE_URL}/picker/">
<style>@font-face{{font-family:"CM Orbitron";src:url("/fonts/cm-orbitron-latin.woff2") format("woff2");font-style:normal;font-weight:400 900;font-display:swap}}@font-face{{font-family:"CM Chakra";src:url("/fonts/cm-chakra-600-latin.woff2") format("woff2");font-style:normal;font-weight:600;font-display:swap}}@font-face{{font-family:"CM Mono";src:url("/fonts/cm-jetbrains-latin.woff2") format("woff2");font-style:normal;font-weight:400 700;font-display:swap}}</style>
<script>try{{if(document.cookie.split('; ').indexOf('night=1')>=0)document.documentElement.classList.add('night')}}catch(e){{}}</script>
<style>{PAGE_CSS}</style><link rel="stylesheet" href="/css/cm-unified-header.css"><script src="/js/cm-unified-header.js"></script>
</head>
<body>
<div class="cm-hudbar cm-design-only dy-pck-design-only cm-u-hud cm-u-only" id="dyPckHud"><span class="cm-hudbar-dot" aria-hidden="true"></span><span class="cm-hudbar-status">SYSTEM ONLINE</span><span class="cm-hudbar-version">CYBERMAP // NODE_CONSOLE v2.6.11</span><span class="cm-hudbar-metrics">LAT 27.4ms · SECTION 07 // SELECTION COMPASS · {stats['sites']} NODES · {stats['combos']} ROUTES</span><span class="cm-hudbar-clock">--:--:--</span><span class="cm-hudbar-tz">UTC+8</span></div>
<header class="top navbar user-info-navbar cm-u-nav">
  <div class="brand">cyberMap / picker</div>
  {UNIFIED_BRAND}
  {UNIFIED_LINKS}
  <div class="spacer"></div>
  <span class="cm-u-util">
  <a class="btn" href="/recipes/">看配方库</a>
  <button class="btn" id="themeBtn" type="button">切换主题</button>
  </span>
</header>
<div class="wrap">
  <section class="hero">
    <div class="tag">Selection compass · 4 步问答 · 随每日收录自动重建</div>
    <h1>AI 工具选型罗盘</h1>
    <p>工具清单回答「有什么」，选型罗盘回答「我该用哪个」。选好部署方式、用途方向、运行平台和预算门槛，即刻从站内 {stats['sites']} 个已验证项目中筛出 {MAX_PICKS} 个候选。每个推荐都写明理由，依据全部来自站内既有证据，不额外探测、不臆造功能。</p>
  </section>
  <section class="qgrid" id="pick-wizard" aria-label="选型问答">
{chr(10).join(fieldsets)}
  </section>
  <div class="result-head">
    <h2>为你推荐</h2>
    <span><span class="status" id="pickStatus">默认展示：全站综合排序</span> <button class="btn" id="resetBtn" type="button">重置</button></span>
  </div>
  <section class="cards" id="pickCards" aria-live="polite">
{initial}
  </section>
  <section class="foot">
    候选由构建期根据站内 sites.json 的分类、方向标签、验证证据（stars 以 api.github.com 实探为准）、健康复检、收录日期与上游变更雷达综合排序；想看同赛道并排细节请去对比矩阵，想看人工审核的组合方案请去情景配方库。
  </section>
</div>
<script type="application/json" id="pickerData">{payload}</script>
<script>
(function(){{
  var data = JSON.parse(document.getElementById('pickerData').textContent);
  var cards = document.getElementById('pickCards');
  var status = document.getElementById('pickStatus');
  function el(tag, cls, text) {{
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }}
  function card(site, entry) {{
    var box = el('article', 'pick-card');
    box.id = 'pick-site-' + entry.i;
    var h = el('h3'), a = el('a', '', site.n);
    a.href = site.u; a.target = '_blank'; a.rel = 'noopener'; h.appendChild(a); box.appendChild(h);
    box.appendChild(el('p', 'desc', site.d));
    var meta = el('div', 'meta');
    meta.appendChild(el('span', 'cat', site.c));
    if (site.s) meta.appendChild(el('span', '', '★' + Number(site.s).toLocaleString('en-US')));
    if (site.h === 'ok') meta.appendChild(el('span', 'ok', '在线'));
    else if (site.h === 'down') meta.appendChild(el('span', 'down', '失效'));
    else if (site.h === 'unverified') meta.appendChild(el('span', '', '未复检'));
    if (site.t) meta.appendChild(el('span', '', site.t + ' 收录'));
    box.appendChild(meta);
    var why = el('div', 'why');
    why.appendChild(el('b', '', '为什么适合你'));
    var list = el('ul');
    entry.r.forEach(function (r) {{ list.appendChild(el('li', '', r)); }});
    why.appendChild(list);
    box.appendChild(why);
    return box;
  }}
  function update() {{
    function val(k) {{
      var elm = document.querySelector('input[name="q-' + k + '"]:checked');
      return elm ? elm.value : 'any';
    }}
    var key = [val('d'), val('p'), val('l'), val('b')].join('-');
    var picks = data.combos[key] || data.combos['any-any-any-any'];
    cards.textContent = '';
    picks.forEach(function (p) {{ cards.appendChild(card(data.sites[p.i], p)); }});
    status.textContent = key === 'any-any-any-any' ? '默认展示：全站综合排序'
      : '已按 ' + picks.length + ' 个匹配结果重新排序';
    Array.prototype.forEach.call(document.querySelectorAll('.opts label'), function (label) {{
      label.classList.toggle('on', !!label.querySelector('input:checked'));
    }});
  }}
  Array.prototype.forEach.call(document.querySelectorAll('input[type="radio"]'), function (input) {{
    input.addEventListener('change', update);
  }});
  document.getElementById('resetBtn').addEventListener('click', function () {{
    ['d','p','l','b'].forEach(function (k) {{
      document.querySelector('input[name="q-' + k + '"][value="any"]').checked = true;
    }});
    update();
  }});
  update();
  function isNight() {{return document.cookie.split('; ').indexOf('night=1')>=0}}
  function apply() {{document.body.classList.toggle('night',isNight())}}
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
def validate(sites: list[dict], combos: dict, html_text: str) -> list[str]:
    expected = len(DEPLOYMENTS) * len(PURPOSES) * len(PLATFORMS) * len(BUDGETS)
    if len(combos) != expected:
        raise ValueError(f"问答组合数不符：期望 {expected}，实际 {len(combos)}")
    for marker in ("SELECTION COMPASS", "选型罗盘", "为什么适合你"):
        if marker not in html_text:
            raise ValueError(f"index.html 缺少关键内容：{marker}")
    for n in range(1, 5):
        if f'id="pick-step-{n}"' not in html_text:
            raise ValueError(f"index.html 缺少问答锚点 pick-step-{n}")
    if 'id="pick-result"' not in html_text and 'id="pickCards"' not in html_text:
        raise ValueError("index.html 缺少结果区")
    if html_text.count('class="pick-card"') != len(combos["any-any-any-any"]):
        raise ValueError("初始推荐卡片数与默认组合不符")
    for key, picks in combos.items():
        if not 1 <= len(picks) <= MAX_PICKS:
            raise ValueError(f"组合 {key} 的推荐数异常：{len(picks)}")
        for p in picks:
            if not 0 <= p["i"] < len(sites) or not p["r"]:
                raise ValueError(f"组合 {key} 的推荐项无效")
    return [f"schema={SCHEMA}", f"sites={len(sites)}", f"combos={len(combos)}"]


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 cyberMap /picker/ AI 工具选型罗盘")
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1],
                    help="cyberMap 仓库根目录")
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    args = ap.parse_args()

    repo = args.repo.resolve()
    try:
        payload, warnings = collect_sites(repo)
        recent, _radar, radar_warn = load_radar(repo)
        if radar_warn:
            warnings = list(warnings) + radar_warn
        sites, ref_day = prepare(payload["sites"], recent)
        for i, s in enumerate(sites):
            s["idx"] = i
        combos = build_combos(sites, ref_day)
        stats = {"sites": len(sites), "combos": len(combos),
                 "all_sites": payload["counts"]["sites"],
                 "ref_day": ref_day.isoformat() if ref_day else None}
        html_text = render_html(sites, combos, stats)
        checks = validate(sites, combos, html_text)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                         ensure_ascii=False, indent=2))
        return 1

    result = {"ok": True, "stats": stats, "checks": checks, "warnings": warnings,
              "outputs": [str(OUT_REL)],
              "default": [sites[p["i"]]["name"] for p in combos["any-any-any-any"]]}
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
