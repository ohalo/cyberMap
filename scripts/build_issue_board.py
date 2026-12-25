#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 outreach/issue-status.json 渲染成发送进度看板 outreach/issue-board.html。

用法：python3 scripts/build_issue_board.py
"""

import io
import json
import os
import re
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "outreach")
STATUS = os.path.join(OUT_DIR, "issue-status.json")
LOG = os.path.join(OUT_DIR, "issue-log.jsonl")
OUT_HTML = os.path.join(OUT_DIR, "issue-board.html")

TPL = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>cyberMap · Issue 发送进度</title>
<style>
:root{--bg:#fbfbfa;--panel:#fff;--ink:#2c2c2a;--ink2:#5f5e5a;--ink3:#888780;
--line:#e6e4dd;--green:#0f6e56;--greenbg:#e1f5ee;--red:#a32d2d;--redbg:#fcebeb;
--amber:#854f0b;--amberbg:#faeeda;--blue:#185fa5;--bluebg:#e6f1fb;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font:14px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Helvetica Neue",Arial,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:32px 20px 80px}
h1{font-size:20px;font-weight:500;margin:0 0 6px}
.sub{color:var(--ink2);font-size:13px;margin:0 0 24px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:20px}
.card{background:var(--panel);border:0.5px solid var(--line);border-radius:12px;padding:1rem 1.1rem}
.lbl{font-size:13px;color:var(--ink2);margin:0 0 4px}
.val{font-size:26px;font-weight:500;line-height:1.2;margin:0}
.ok .val{color:var(--green)}.bad .val{color:var(--red)}.pend .val{color:var(--ink3)}
.bar{height:8px;border-radius:5px;background:#f1efe8;overflow:hidden;display:flex;margin:14px 0 24px}
.bar i{display:block;height:100%}
.bar .s{background:var(--green)}.bar .f{background:var(--red)}.bar .p{background:#d3d1c7}
table{width:100%;border-collapse:collapse;background:var(--panel);
border:0.5px solid var(--line);border-radius:12px;overflow:hidden}
th{text-align:left;font-weight:500;font-size:12px;color:var(--ink3);padding:10px 12px;
background:#f5f4f1;border-bottom:0.5px solid var(--line);white-space:nowrap}
td{padding:9px 12px;border-bottom:0.5px solid var(--line);font-size:13px;vertical-align:middle}
tr:last-child td{border-bottom:none}
tr:hover{background:#faf9f7}
.num{font-variant-numeric:tabular-nums;white-space:nowrap}
.pill{display:inline-block;padding:2px 9px;border-radius:20px;font-size:12px;white-space:nowrap}
.pill.sent{background:var(--greenbg);color:var(--green)}
.pill.failed{background:var(--redbg);color:var(--red)}
.pill.pending{background:#f1efe8;color:var(--ink3)}
a{color:var(--blue);text-decoration:none}a:hover{text-decoration:underline}
.o{color:var(--ink3);font-size:12px}
.muted{color:var(--ink3)}
.hint{background:var(--bluebg);border:0.5px solid #b5d4f4;border-radius:10px;
padding:13px 17px;font-size:13px;color:var(--ink2);margin:0 0 22px}
.hint b{color:var(--ink);font-weight:500}
.empty{background:var(--panel);border:0.5px dashed var(--line);border-radius:12px;
padding:40px;text-align:center;color:var(--ink3);font-size:13px}
.alert{background:var(--redbg);border:0.5px solid #f7c1c1;border-radius:10px;
padding:13px 17px;font-size:13px;color:#791f1f;margin:0 0 20px}
.alert b{font-weight:500;color:#501313}
.alert code{background:#fff;padding:1px 6px;border-radius:4px;border:0.5px solid #f7c1c1}
.alert.info{background:var(--bluebg);border-color:#b5d4f4;color:#123f6e}
.alert.info b{color:#0d3057}
.alert.info code{background:#fff;border-color:#b5d4f4}
</style></head><body><div class="wrap">
<h1>cyberMap · Issue 发送进度</h1>
<p class="sub">生成于 {{GENERATED}} · 数据源 outreach/issue-status.json</p>
<div class="cards">
  <div class="card ok"><p class="lbl">已发成功</p><p class="val">{{NSENT}}</p></div>
  <div class="card bad"><p class="lbl">失败</p><p class="val">{{NFAIL}}</p></div>
  <div class="card pend"><p class="lbl">待发</p><p class="val">{{NPEND}}</p></div>
  <div class="card"><p class="lbl">今日已发</p><p class="val">{{TODAY}}</p></div>
  <div class="card"><p class="lbl">累计尝试</p><p class="val">{{NATTEMPT}}</p></div>
  <div class="card pend"><p class="lbl">未扫描</p><p class="val">{{NUNSCAN}}</p></div>
</div>
{{ALERT}}
<div class="bar"><i class="s" style="width:{{WSENT}}%"></i><i class="f" style="width:{{WFAIL}}%"></i><i class="p" style="width:{{WPEND}}%"></i></div>
<div class="hint"><b>怎么看这个页面：</b>「已发成功」= GitHub 返回 201，链接可点开即见；「失败」= 被拒（多为配额耗尽或仓库禁 issue）；
「待发」= 队列中还没动的。失败条目会记下 http 状态码和原因，重跑 send 会自动重试它们。</div>
{{BODY}}
</div></body></html>
"""


def esc(s):
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def main():
    st = {}
    if os.path.exists(STATUS):
        with io.open(STATUS, encoding="utf-8") as f:
            st = json.load(f)
    items = st.get("items", {}) or {}
    daily = st.get("daily_counts", {}) or {}

    rows = []
    for key, v in items.items():
        s = v.get("status", "pending")
        if s == "sent":
            pill = "<span class='pill sent'>已发</span>"
        elif s == "failed":
            pill = "<span class='pill failed'>失败</span>"
        else:
            pill = "<span class='pill pending'>待发</span>"
        link = ""
        if v.get("issue_url"):
            link = "<a href='%s' target='_blank' rel='noopener'>#%s</a>" % (
                esc(v["issue_url"]), esc(v.get("issue_number")))
        err = ""
        if s == "failed":
            err = "<div class='o'>http=%s %s</div>" % (esc(v.get("http")), esc(v.get("error")))
        sent_at = v.get("sent_at") or v.get("last_checked") or ""
        det = v.get("detected_by")
        rows.append(
            "<tr><td class='num'>%s</td><td>%s</td><td class='num'>%s</td>"
            "<td>%s</td><td>%s</td><td>%s</td><td class='num'>%s</td><td>%s</td>"
            "<td class='muted'>%s</td></tr>" % (
                esc(v.get("rank") or "-"), esc(v.get("plugin")), esc(v.get("repo_path")),
                pill, link, err, esc(v.get("attempts") or 0), esc(sent_at[:16]),
                ("手发认领" if det == "scan" else "")))

    nsent = sum(1 for v in items.values() if v.get("status") == "sent")
    nfail = sum(1 for v in items.values() if v.get("status") == "failed")
    npend = sum(1 for v in items.values() if v.get("status") == "pending")
    # 未被 scan 覆盖的目标不算待发，看板只统计已知状态的条目
    nknown = nsent + nfail + npend
    # 目标池总数（来自 outreach-data.json），未扫描过的部分标为「未扫描」
    ntarget = 0
    tdata = os.path.join(OUT_DIR, "outreach-data.json")
    if os.path.exists(tdata):
        with io.open(tdata, encoding="utf-8") as f:
            td = json.load(f)
        ntarget = sum(1 for r in td.get("records", [])
                      if r.get("tier") == "A" and not r.get("is_org"))
    natt = sum(v.get("attempts", 0) for v in items.values())
    total = max(nknown, 1)
    today = daily.get(datetime.now(timezone.utc).strftime("%Y-%m-%d"), 0)

    perm_alert = ""
    perm_fail = [v for v in items.values()
                 if v.get("status") == "failed" and v.get("http") == 403
                 and "personal access token" in (v.get("error") or "").lower()]
    # 没有失败记录、但存在待发目标时，也提示可一键自检 token 权限
    n_pending = sum(1 for v in items.values() if v.get("status") == "pending")
    if not perm_fail and n_pending:
        perm_alert = (
            "<div class='alert info'><b>待发 %d 条。</b>若发送时报 403，"
            "说明 token 缺 Issues 写权限 —— 先跑 <code>python3 scripts/check_token.py</code> 自检，"
            "或改用 <code>outreach/manual-queue.html</code> 手动队列（不需要 token）。</div>"
            % n_pending)
    if perm_fail:
        perm_alert = ("<div class='alert'><b>Token 缺少 Issues 写权限，发送被 GitHub 拒绝。</b><br>"
                      "编辑 <code>https://github.com/settings/personal-access-tokens</code> → "
                      "把 <b>Issues</b> 改为 <b>Read and write</b>，"
                      "Repository access 选 <b>All repositories</b>（只读的 Public repositories 不够）。"
                      "改完直接重跑 <code>python3 scripts/run_outreach.py --limit 15</code> 即可，"
                      "已发记录不会重复。</div>")

    if ntarget > nknown:
        rows.append("<tr><td class='num'>-</td><td class='muted'>（还有 %d 个目标未扫描，"
                    "配 token 后跑 scan 即可纳入统计）</td><td></td><td>"
                    "<span class='pill pending'>未扫描</span></td><td></td><td></td>"
                    "<td class='num'>-</td><td class='muted'>-</td><td></td></tr>"
                    % (ntarget - nknown))

    if rows:
        rows.sort(key=lambda r: (r.count("已发") < 0, ))
        body = ("<table><thead><tr><th>排名</th><th>插件</th><th>仓库</th><th>状态</th>"
                "<th>Issue</th><th>错误</th><th>尝试</th><th>时间</th><th>备注</th>"
                "</tr></thead><tbody>%s</tbody></table>" % "\n".join(rows))
    else:
        body = ("<div class='empty'>还没有发送记录。<br>先跑 "
                "<code>python3 scripts/send_issues.py send --limit 15 --dry-run</code> 看计划，"
                "确认后再去掉 --dry-run 实际发送。</div>")

    html = (TPL.replace("{{GENERATED}}", datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M"))
            .replace("{{NSENT}}", str(nsent)).replace("{{NFAIL}}", str(nfail))
            .replace("{{NPEND}}", str(npend)).replace("{{TODAY}}", str(today))
            .replace("{{NATTEMPT}}", str(natt))
            .replace("{{NUNSCAN}}", str(max(ntarget - nknown, 0)))
            .replace("{{WSENT}}", "%.1f" % (nsent * 100.0 / total))
            .replace("{{WFAIL}}", "%.1f" % (nfail * 100.0 / total))
            .replace("{{WPEND}}", "%.1f" % (npend * 100.0 / total))
            .replace("{{ALERT}}", perm_alert)
            .replace("{{BODY}}", body))

    with io.open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    print("进度看板已生成: %s" % OUT_HTML)
    print("已发 %d · 失败 %d · 待发 %d · 今日 %d" % (nsent, nfail, npend, today))


if __name__ == "__main__":
    main()
