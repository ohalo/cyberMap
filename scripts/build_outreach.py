#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成插件作者外联清单（outreach list）。

数据源：
  source/rank/data/top100.json       -- 榜单 top100（含 canonical=owner/repo、rank、rank_delta、stars）
  source/rank/data/marketplace.json  -- 全量插件池（含 author/homepage/repo）

输出：
  source/rank/data/outreach-cache.json  GitHub 用户信息缓存（增量复用，避免撞限流）
  outreach/outreach-data.json           结构化清单
  outreach/contacts.csv                 可直接导入表格 / 邮件客户端
  outreach/outreach-board.html          浏览器里用的外联看板（复制话术、跳转 X/GitHub）

用法：
  python3 scripts/build_outreach.py --limit 50      # 拉前 50 位作者的 GitHub 资料
  python3 scripts/build_outreach.py --refresh        # 忽略缓存重新拉（注意限流）
"""

import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import OrderedDict
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP100 = os.path.join(ROOT, "source/rank/data/top100.json")
MARKETPLACE = os.path.join(ROOT, "source/rank/data/marketplace.json")
CACHE = os.path.join(ROOT, "source/rank/data/outreach-cache.json")
OUT_DIR = os.path.join(ROOT, "outreach")
OUT_JSON = os.path.join(OUT_DIR, "outreach-data.json")
OUT_CSV = os.path.join(OUT_DIR, "contacts.csv")
OUT_HTML = os.path.join(OUT_DIR, "outreach-board.html")

UA = "cybermap-outreach/1.0 (+https://cybermap.halo26812.eu.org/)"
ORG_HINT = {
    "google", "deepseek-ai", "volcengine", "anthropics", "adobe", "airtable",
    "microsoft", "meta", "openai", "facebook", "apple", "amazon", "aws",
    "salesforceaieresearch", "aikidosec", "42crunch", "sentry", "stripe",
    "vercel", "netlify", "cloudflare", "supabase", "mongodb", "github",
}


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def gh_user(login, cache, refresh=False):
    """取 GitHub 用户资料。匿名 API 限流 60/h，命中缓存则不消耗配额。"""
    key = login.lower()
    if not refresh and key in cache:
        return cache[key]
    url = "https://api.github.com/users/%s" % urllib.parse.quote(login)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            rec = {
                "login": data.get("login"),
                "name": data.get("name") or "",
                "type": data.get("type") or "User",
                "twitter": data.get("twitter_username") or "",
                "blog": data.get("blog") or "",
                "email": data.get("email") or "",
                "company": data.get("company") or "",
                "bio": (data.get("bio") or "")[:200],
                "followers": data.get("followers") or 0,
                "public_repos": data.get("public_repos") or 0,
                "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            cache[key] = rec
            return rec
    except urllib.error.HTTPError as e:
        if e.code == 404:
            rec = {"login": login, "error": "404 no such user", "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        elif e.code in (403, 429):
            rec = {"login": login, "error": "rate_limited", "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        else:
            rec = {"login": login, "error": "http_%s" % e.code, "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        cache[key] = rec
        return rec
    except Exception as exc:  # 网络抖动
        rec = {"login": login, "error": "net:%s" % exc.__class__.__name__, "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        cache[key] = rec
        return rec


def collect():
    """汇总候选：Tier A = top100 榜单（有排名这个强理由），Tier B = marketplace 补充池。"""
    top = load_json(TOP100)
    market = load_json(MARKETPLACE)

    seen = OrderedDict()
    for item in top.get("overall", []):
        canon = item.get("canonical") or ""
        owner = canon.split("/")[0] if "/" in canon else ""
        if not owner:
            continue
        seen.setdefault(owner.lower(), {
            "owner": owner,
            "tier": "A",
            "rank": item.get("rank"),
            "rank_delta": item.get("rank_delta"),
            "score": item.get("score"),
            "stars": item.get("stars"),
            "plugin": item.get("name"),
            "platform": item.get("primary_platform"),
            "repo": item.get("url"),
            "detail": "https://cybermap.halo26812.eu.org/rank/%s" % (item.get("detail_url") or ""),
        })

    for item in market.get("items", []):
        owner = (item.get("author") or "").strip()
        if not owner or "/" in owner:
            continue
        key = owner.lower()
        if key in seen:
            continue
        seen[key] = {
            "owner": owner,
            "tier": "B",
            "rank": None,
            "rank_delta": None,
            "score": None,
            "stars": None,
            "plugin": item.get("name"),
            "platform": item.get("platform"),
            "repo": item.get("repo"),
            "homepage": item.get("homepage"),
            "detail": "",
        }

    return top.get("date"), list(seen.values())


def build_message(rec):
    """生成给作者的话术（英文，AI 开发者社区通用）。"""
    if rec["tier"] == "A" and rec.get("rank"):
        delta = rec.get("rank_delta")
        if delta is not None and delta > 0:
            move = " It moved up %d places since yesterday." % delta
        elif delta is not None and delta < 0:
            move = ""
        else:
            move = ""
        return (
            "Hi {name} - I built a daily ranking of AI agent plugins across Codex, Claude Code, "
            "dsh and WorkBuddy. {plugin} is currently #{rank} overall.{move}\n\n"
            "No pitch - just wanted you to know where you stand. If it's useful, feel free to "
            "share it: {detail}\n\n"
            "If you'd rather not be listed, reply and I'll take it down."
        ).format(
            name=rec.get("display_name") or rec["owner"],
            plugin=rec.get("plugin") or rec["owner"],
            rank=rec["rank"],
            move=move,
            detail=rec.get("detail") or "https://cybermap.halo26812.eu.org/rank/",
        )
    return (
        "Hi {name} - I run a daily ranking of AI agent plugins (Codex / Claude Code / dsh / "
        "WorkBuddy). Your {plugin} is in the pool. Here's the full board: {detail}\n\n"
        "No pitch - just an open directory of what's out there. Reply if you'd like it removed."
    ).format(
        name=rec.get("display_name") or rec["owner"],
        plugin=rec.get("plugin") or rec["owner"],
        detail=rec.get("detail") or "https://cybermap.halo26812.eu.org/rank/",
    )


def build_zh_message(rec):
    """中文版话术（用于国内作者 / 微信 / 知乎私信）。"""
    if rec["tier"] == "A" and rec.get("rank"):
        delta = rec.get("rank_delta") or 0
        move = "，较昨日上升 %d 位" % delta if delta > 0 else ""
        return (
            "{name} 你好，我做了一个跨 Codex / Claude Code / dsh / WorkBuddy 的 AI 插件每日榜单，"
            "{plugin} 目前排在第 {rank} 名{move}。\n\n"
            "不是推销，只是想让你知道自己的位置。觉得有用的话可以直接分享这个链接：{detail}\n\n"
            "如果不想被收录，回一句我就撤掉。"
        ).format(
            name=rec.get("display_name") or rec["owner"],
            plugin=rec.get("plugin") or rec["owner"],
            rank=rec["rank"],
            move=move,
            detail=rec.get("detail") or "https://cybermap.halo26812.eu.org/rank/",
        )
    return (
        "{name} 你好，我做了一个跨 Codex / Claude Code / dsh / WorkBuddy 的 AI 插件每日榜单，"
        "你的 {plugin} 在收录池里。完整榜单：{detail}\n\n"
        "不是推销，只是一个开放的目录。不想被收录的话说一声我就撤。"
    ).format(
        name=rec.get("display_name") or rec["owner"],
        plugin=rec.get("plugin") or rec["owner"],
        detail=rec.get("detail") or "https://cybermap.halo26812.eu.org/rank/",
    )


def x_intent(rec, text):
    handle = rec.get("twitter")
    if not handle:
        return ""
    import urllib.parse
    return "https://twitter.com/intent/tweet?screen_name=%s&text=%s" % (
        urllib.parse.quote("@" + handle.lstrip("@")),
        urllib.parse.quote(text[:250]),
    )


def github_issue_url(rec, text):
    """GitHub 预填 issue 链接：点开即写好标题和正文，作者只需点 Submit。"""
    repo = rec.get("repo") or ""
    if not repo or "github.com/" not in repo:
        return ""
    owner_repo = repo.split("github.com/", 1)[1].strip("/")
    if "/" not in owner_repo:
        return ""
    import urllib.parse
    title = rec.get("issue_title") or "Your plugin ranked #%s on the AI plugin leaderboard" % rec.get("rank", "")
    return "https://github.com/%s/issues/new?title=%s&body=%s" % (
        owner_repo,
        urllib.parse.quote(title),
        urllib.parse.quote(text),
    )


def mailto_url(rec, text):
    if not rec.get("email"):
        return ""
    import urllib.parse
    subject = rec.get("issue_title") or "Your plugin on the AI plugin leaderboard"
    return "mailto:%s?subject=%s&body=%s" % (
        urllib.parse.quote(rec["email"]),
        urllib.parse.quote(subject),
        urllib.parse.quote(text),
    )


def write_csv(records):
    os.makedirs(OUT_DIR, exist_ok=True)
    cols = ["tier", "rank", "rank_delta", "plugin", "owner", "display_name", "type",
            "twitter", "email", "blog", "repo", "detail_url", "stars", "x_intent_url"]
    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in records:
            w.writerow({c: r.get(c, "") for c in cols})


def write_html(records, rank_date):
    os.makedirs(OUT_DIR, exist_ok=True)
    rows = []
    for r in records:
        msg = r.get("message", "")
        zmsg = r.get("message_zh", "")
        rows.append(
            "<tr data-tier='{tier}' data-search='{search}'>"
            "<td class='num'>{rank}</td>"
            "<td><div class='p'>{plugin}</div><div class='o'>{owner}</div></td>"
            "<td class='num'>{delta}</td>"
            "<td class='num'>{stars}</td>"
            "<td class='c'><a href='{gh}' target='_blank' rel='noopener'>{display}</a>"
            "<div class='o who'>{type}{orgtag}</div></td>"
            "<td class='c'>{twitter}{sep}{email}{sep2}{blog}</td>"
            "<td class='c act'>"
            "<button class='btn copy' data-msg='{msg}' data-zh='{zmsg}'>复制话术</button>"
            "{xlink}{issuelink}{maillink}{ghlink}"
            "</td></tr>".format(
                tier=r.get("tier", ""),
                search=(str(r.get("plugin", "")) + str(r.get("owner", ""))).lower().replace("'", ""),
                rank=r.get("rank") or "-",
                plugin=r.get("plugin") or "",
                owner=r.get("owner") or "",
                delta=(("+" + str(r["rank_delta"])) if (r.get("rank_delta") or 0) > 0 else (r.get("rank_delta") if r.get("rank_delta") is not None else "-")),
                stars=r.get("stars") or "-",
                gh=r.get("gh_url") or "",
                display=r.get("display_name") or r.get("owner") or "",
                type=r.get("type") or "",
                orgtag=(" <span class='org'>大厂</span>" if r.get("is_org") else ""),
                twitter=("<a href='https://twitter.com/{t}' target='_blank' rel='noopener'>@{t}</a>".format(t=r["twitter"]) if r.get("twitter") else ""),
                email=("<a href='mailto:{e}'>{e}</a>".format(e=r["email"]) if r.get("email") else ""),
                blog=("<a href='{b}' target='_blank' rel='noopener'>主页</a>".format(b=r["blog"]) if r.get("blog") else ""),
                sep=("&nbsp;·&nbsp;" if r.get("twitter") else ""),
                sep2=("&nbsp;·&nbsp;" if (r.get("email") and r.get("blog")) else ""),
                msg=msg.replace("'", "&#39;").replace("\n", "&#10;"),
                zmsg=zmsg.replace("'", "&#39;").replace("\n", "&#10;"),
                xlink=("<a class='btn' href='{u}' target='_blank' rel='noopener'>公开提及</a>".format(u=r["x_intent"]) if r.get("x_intent") else ""),
                issuelink=("<a class='btn issue' href='{u}' target='_blank' rel='noopener'>提 Issue</a>".format(u=r["gh_issue"]) if r.get("gh_issue") else ""),
                maillink=("<a class='btn ghost' href='{u}'>邮件</a>".format(u=r["mail"]) if r.get("mail") else ""),
                ghlink=("<a class='btn ghost' href='{u}' target='_blank' rel='noopener'>GitHub</a>".format(u=r.get("gh_url") or "") if r.get("gh_url") else ""),
            )
        )
    table = "\n".join(rows)
    html = (TEMPLATE.replace("{{ROWS}}", table).replace("{{DATE}}", str(rank_date or ""))
            .replace("{{CONTACTABLE}}", str(sum(1 for r in records if r.get("twitter") or r.get("email"))))
            .replace("{{TIERA}}", str(sum(1 for r in records if r["tier"] == "A"))))
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)


TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>cyberMap · 插件作者外联看板</title>
<style>
:root{--bg:#fbfbfa;--panel:#fff;--ink:#2c2c2a;--ink2:#5f5e5a;--ink3:#888780;
--line:#e6e4dd;--blue:#185fa5;--bluebg:#e6f1fb;--green:#0f6e56;--greenbg:#e1f5ee;
--amber:#854f0b;--amberbg:#faeeda;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font:14px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Helvetica Neue",Arial,sans-serif}
.wrap{max-width:1340px;margin:0 auto;padding:32px 20px 80px}
h1{font-size:20px;font-weight:500;margin:0 0 6px}
.sub{color:var(--ink2);font-size:13px;margin:0 0 24px}
.bar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:16px}
input[type=search]{flex:1;min-width:220px;padding:9px 12px;border:1px solid var(--line);
border-radius:8px;background:var(--panel);font:inherit;font-size:13px;color:var(--ink)}
.tab{padding:7px 14px;border:1px solid var(--line);border-radius:8px;background:var(--panel);
cursor:pointer;font-size:13px;color:var(--ink2)}
.tab.on{background:var(--bluebg);border-color:#b5d4f4;color:var(--blue)}
.count{margin-left:auto;font-size:12px;color:var(--ink3)}
table{width:100%;border-collapse:collapse;background:var(--panel);
border:1px solid var(--line);border-radius:12px;overflow:hidden}
th{text-align:left;font-weight:500;font-size:12px;color:var(--ink3);padding:10px 12px;
background:#f5f4f1;border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:middle;font-size:13px}
tr:last-child td{border-bottom:none}
tr:hover{background:#faf9f7}
.num{font-variant-numeric:tabular-nums;white-space:nowrap}
.p{font-weight:500}
.o{color:var(--ink3);font-size:12px;overflow-wrap:anywhere}
.who{white-space:nowrap}
.c{white-space:nowrap}
.c a{margin-right:2px}
.org{display:inline-block;margin-left:4px;padding:1px 6px;border-radius:5px;
background:#f1efe8;color:#888780;font-size:11px;border:0.5px solid var(--line)}
.c a{color:var(--blue);text-decoration:none}
.c a:hover{text-decoration:underline}
.act{white-space:nowrap}
.btn{display:inline-block;margin:2px 4px 2px 0;padding:5px 11px;border:1px solid var(--line);
border-radius:7px;background:#fff;color:var(--ink);font-size:12px;cursor:pointer;text-decoration:none;
line-height:1.4}
.btn:hover{border-color:#b4b2a9;background:#f5f4f1}
.btn.ghost{color:var(--ink2)}
.btn.copy{background:var(--greenbg);border-color:#9fe1cb;color:var(--green)}
.btn.issue{background:var(--amberbg);border-color:#fac775;color:var(--amber)}
.hint{background:var(--bluebg);border:1px solid #b5d4f4;border-radius:10px;
padding:14px 18px;font-size:13px;color:var(--ink2);margin:16px 0 24px}
.hint b{color:var(--ink);font-weight:500}
.hint ol{margin:8px 0 0;padding-left:20px}
.hint li{margin:4px 0}
</style></head><body><div class="wrap">
<h1>cyberMap · 插件作者外联看板</h1>
<p class="sub">榜单快照 {{DATE}} · 候选 {{TIERA}}+ 位（Tier A 有排名）· 已解析到联系方式 {{CONTACTABLE}} 位</p>
<div class="hint"><b>四步走通一整轮：</b>
<ol>
<li><b>复制话术</b> —— 点「复制话术」拿到一段现成的英文私信（含他的名次和涨跌幅），再点一次切中文。</li>
<li><b>公开提及</b> —— 点「公开提及」打开 X 预填好的推文并 @ 他。这条是<b>公开</b>的，别的作者也能看见，是主要杠杆。</li>
<li><b>提 Issue</b> —— 点「提 Issue」打开作者仓库的 issue 页面，标题正文都写好了，只剩点 Submit。开发者最常看这里。</li>
<li><b>邮件</b> —— 只有公开邮箱的少数人有，优先级最低。</li>
</ol>
排序建议：Tier A（有名次）先做，第 1–10 名最容易转；涨幅 +100 以上的（dsh-media-desk 涨 174 名）话头最强。</div>
<div class="bar">
<input type="search" id="q" placeholder="搜索插件名或作者…">
<span class="tab on" data-f="all">全部</span>
<span class="tab" data-f="A">Tier A · 有排名</span>
<span class="tab" data-f="B">Tier B · 补充池</span>
<span class="count" id="cnt"></span>
</div>
<table><thead><tr>
<th>排名</th><th>插件</th><th>较昨日</th><th>Stars</th><th>作者</th><th>联系方式</th><th>操作</th>
</tr></thead><tbody>{{ROWS}}</tbody></table>
</div>
<script>
const rows=[...document.querySelectorAll('tbody tr')];
let mode='all';
function apply(){
  const q=document.getElementById('q').value.trim().toLowerCase();
  let n=0;
  rows.forEach(r=>{
    const okMode=(mode==='all')||(r.dataset.tier===mode);
    const okQ=!q||r.dataset.search.includes(q);
    const show=okMode&&okQ;
    r.style.display=show?'':'none';
    if(show)n++;
  });
  document.getElementById('cnt').textContent='显示 '+n+' / '+rows.length;
}
document.querySelectorAll('.tab').forEach(t=>t.onclick=()=>{
  document.querySelectorAll('.tab').forEach(x=>x.classList.remove('on'));
  t.classList.add('on');mode=t.dataset.f;apply();
});
document.getElementById('q').addEventListener('input',apply);
document.querySelectorAll('.copy').forEach(b=>b.onclick=async()=>{
  const txt=(b.dataset.lang==='zh'?b.dataset.zh:b.dataset.msg)
    .replace(/&#10;/g,'\\n').replace(/&#39;/g,"'");
  try{await navigator.clipboard.writeText(txt);b.textContent='已复制 ✓';}
  catch(e){const ta=document.createElement('textarea');ta.value=txt;document.body.appendChild(ta);
  ta.select();document.execCommand('copy');b.textContent='已复制 ✓';}
  b.dataset.lang=(b.dataset.lang==='zh')?'en':'zh';
  setTimeout(()=>b.textContent='复制话术',1800);
});
apply();
</script></body></html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=50, help="本次最多拉取多少位作者的 GitHub 资料")
    ap.add_argument("--refresh", action="store_true", help="忽略缓存重新拉取")
    args = ap.parse_args()

    rank_date, cands = collect()
    cache = {} if args.refresh and not os.path.exists(CACHE) else (load_json(CACHE) if os.path.exists(CACHE) else {})

    tier_a = [c for c in cands if c["tier"] == "A"]
    tier_b = [c for c in cands if c["tier"] == "B"]
    ordered = tier_a + tier_b

    fetched = not_fetched = 0
    cache_hits = 0
    records = []
    for c in ordered:
        key = c["owner"].lower()
        need_fetch = args.refresh or (key not in cache)
        if need_fetch:
            if fetched >= args.limit:
                not_fetched += 1
                u = {"login": c["owner"], "type": "?", "twitter": "", "email": "", "blog": "", "name": ""}
            else:
                u = gh_user(c["owner"], cache, refresh=args.refresh)
                fetched += 1
                time.sleep(0.4)
        else:
            u = cache.get(key, {"login": c["owner"], "type": "?"})
            cache_hits += 1

        rec = dict(c)
        rec["display_name"] = u.get("name") or ""
        rec["type"] = u.get("type") or ""
        rec["twitter"] = u.get("twitter") or ""
        rec["email"] = u.get("email") or ""
        rec["blog"] = u.get("blog") or ""
        rec["gh_url"] = "https://github.com/%s" % c["owner"]
        rec["is_org"] = (u.get("type") == "Organization") or (c["owner"].lower() in ORG_HINT)
        rec["message"] = build_message(rec)
        rec["message_zh"] = build_zh_message(rec)
        rec["x_intent"] = x_intent(rec, rec["message"])
        rec["gh_issue"] = github_issue_url(rec, rec["message"])
        rec["mail"] = mailto_url(rec, rec["message"])
        records.append(rec)

    save_json(CACHE, cache)
    save_json(OUT_JSON, {"rank_date": rank_date, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                          "fetched_this_run": fetched, "cache_hits": cache_hits,
                          "deferred": not_fetched, "records": records})
    write_csv(records)
    write_html(records, rank_date)

    with_twitter = sum(1 for r in records if r.get("twitter"))
    with_email = sum(1 for r in records if r.get("email"))
    contactable = sum(1 for r in records if r.get("twitter") or r.get("email") or r.get("blog"))
    tier_a_n = sum(1 for r in records if r["tier"] == "A")
    tier_a_contact = sum(1 for r in records if r["tier"] == "A" and (r.get("twitter") or r.get("email") or r.get("blog")))
    print("榜单快照: %s" % rank_date)
    print("候选作者: %d (TierA %d / TierB %d)" % (len(records), tier_a_n, len(records) - tier_a_n))
    print("本次拉取 GitHub 资料: %d | 命中缓存: %d | 本轮未拉取: %d" % (fetched, cache_hits, not_fetched))
    print("联系方式覆盖: X %d / 邮箱 %d / 任一渠道 %d" % (with_twitter, with_email, contactable))
    print("Tier A 可联系: %d / %d" % (tier_a_contact, tier_a_n))
    print("输出: %s / %s / %s" % (OUT_HTML, OUT_CSV, OUT_JSON))


if __name__ == "__main__":
    sys.exit(main())
