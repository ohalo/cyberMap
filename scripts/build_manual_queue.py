#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「手动发送队列」页面 —— 完全不依赖 GitHub token 的备选路径。

为什么需要这个：
    GitHub 创建 issue 需要 token 的 Issues 写权限。若 token 权限不足/未配，
    仍可走人工路径：点「打开并预填」→ GitHub 表单已填好标题正文 → 点 Submit。

相比原来的 outreach-board.html，这个页面多了：
  1. **进度记账**（localStorage 持久化，刷新不丢）—— 直接解决「发着发着不知道发多少」
  2. **下一个待发按钮** —— 一键跳到下一个未完成的，节奏不间断
  3. **批量复制** —— 连续发时可一次性取标题+正文
  4. 标题/正文复用 send_issues.py 的同一套生成逻辑，保证与 API 发送的完全一致
     （scan 认领时能识别为同一条，不会重复打扰）

用法:
    python3 scripts/build_manual_queue.py
    # 产物: outreach/manual-queue.html
"""
import html
import io
import json
import os
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "outreach")
DATA = os.path.join(OUT_DIR, "outreach-data.json")
STATUS = os.path.join(OUT_DIR, "issue-status.json")
OUT_HTML = os.path.join(OUT_DIR, "manual-queue.html")

sys.path.insert(0, os.path.join(ROOT, "scripts"))


def load_json(path, default=None):
    if not os.path.exists(path):
        return default if default is not None else {}
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def import_send_issues():
    """复用 send_issues 的标题/正文生成，避免两套文案不一致。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "send_issues", os.path.join(ROOT, "scripts", "send_issues.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_rows(si):
    data = load_json(DATA, {})
    status = load_json(STATUS, {})
    items = status.get("items", {})

    rows = []
    for rec in data.get("records", []):
        if rec.get("tier") != "A":
            continue
        if rec.get("is_org"):
            continue
        rp = si.repo_path(rec)
        if not rp or "/" not in rp:
            continue
        rec = dict(rec)
        rec["repo_path"] = rp
        rec["_title"] = si.build_title(rec)
        rec["_body"] = si.build_body(rec)
        key = rec["owner"].lower() + "|" + (rec.get("plugin") or "")
        prev = items.get(key, {})
        rec["_sent_before"] = bool(prev.get("status") == "sent")
        rec["_issue_url"] = prev.get("issue_url") or ""
        rows.append(rec)

    # 排序：先按排名，涨幅大的靠前
    def prio(r):
        return (r.get("rank") or 999, -(r.get("rank_delta") or 0))
    rows.sort(key=prio)
    return rows


TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>cyberMap · 手动发送队列</title>
<style>
:root{--bg:#fbfbfa;--panel:#fff;--ink:#2c2c2a;--ink2:#5f5e5a;--ink3:#8a8984;
--line:#e6e4dd;--blue:#185fa5;--bluebg:#e6f1fb;--green:#0f6e56;--greenbg:#e1f5ee;
--amber:#854f0b;--amberbg:#faeeda;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font:14px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Helvetica Neue",Arial,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:28px 20px 90px}
h1{font-size:20px;font-weight:500;margin:0 0 6px}
.sub{color:var(--ink2);font-size:13px;margin:0 0 18px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(132px,1fr));gap:10px;margin-bottom:16px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:11px;padding:12px 14px}
.card .lbl{color:var(--ink3);font-size:12px;margin:0 0 4px}
.card .val{font-size:22px;font-weight:500;margin:0;font-variant-numeric:tabular-nums}
.card.done .val{color:var(--green)}
.bar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:14px}
.btn{display:inline-block;padding:8px 14px;border:1px solid var(--line);border-radius:8px;
background:#fff;color:var(--ink);font-size:13px;cursor:pointer;text-decoration:none;line-height:1.4}
.btn:hover{border-color:#b4b2a9;background:#f5f4f1}
.btn.primary{background:var(--blue);border-color:var(--blue);color:#fff}
.btn.primary:hover{background:#14518c}
.btn.green{background:var(--greenbg);border-color:#9fe1cb;color:var(--green)}
.hint{background:var(--amberbg);border:1px solid #fac775;border-radius:10px;
padding:13px 17px;font-size:13px;color:#5c3a08;margin:0 0 18px}
.hint b{font-weight:600}
.hint ol{margin:8px 0 0;padding-left:20px}
.hint li{margin:4px 0}
table{width:100%;border-collapse:collapse;background:var(--panel);
border:1px solid var(--line);border-radius:12px;overflow:hidden}
th{text-align:left;font-weight:500;font-size:12px;color:var(--ink3);padding:10px 12px;
background:#f5f4f1;border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:middle;font-size:13px}
tr:last-child td{border-bottom:none}
tr:hover{background:#faf9f7}
tr.done{background:#f7fbf9}
tr.done .p{color:var(--ink3);text-decoration:line-through}
tr.done:hover{background:#f2f9f6}
.num{font-variant-numeric:tabular-nums;white-space:nowrap}
.p{font-weight:500}
.o{color:var(--ink3);font-size:12px;overflow-wrap:anywhere}
.d{font-size:12px}
.up{color:#c0392b;font-weight:500}
.down{color:#0f6e56;font-weight:500}
.c{white-space:nowrap}
.acts{white-space:nowrap}
.acts .btn{margin:2px 3px 2px 0;padding:4px 9px;font-size:12px}
.chk{display:inline-block;width:17px;height:17px;vertical-align:-3px;cursor:pointer;
accent-color:var(--green)}
.chkrow{display:flex;align-items:center;gap:7px;cursor:pointer;white-space:nowrap}
.pill{display:inline-block;padding:2px 8px;border-radius:5px;font-size:11px;
background:#f1efe8;color:#8a8984;border:0.5px solid var(--line)}
.pill.done{background:var(--greenbg);color:var(--green);border-color:#9fe1cb}
.pill.old{background:var(--bluebg);color:var(--blue);border-color:#b5d4f4}
#toast{position:fixed;left:50%;bottom:28px;transform:translateX(-50%);
background:#2c2c2a;color:#fff;padding:10px 20px;border-radius:9px;font-size:13px;
opacity:0;pointer-events:none;transition:opacity .18s}
#toast.on{opacity:1}
.dl{margin-top:22px;padding-top:16px;border-top:1px solid var(--line);
font-size:13px;color:var(--ink2)}
.dl code{background:#f1efe8;padding:2px 7px;border-radius:5px;font-size:12px}
</style></head><body><div class="wrap">
<h1>cyberMap · 手动发送队列</h1>
<p class="sub">共 <span id="total"></span> 个目标（Tier A 个人开发者，已排除大厂）· 进度自动存在本机浏览器，刷新不丢</p>

<div class="cards">
  <div class="card"><p class="lbl">总目标</p><p class="val" id="cTotal">0</p></div>
  <div class="card done"><p class="lbl">本轮已发</p><p class="val" id="cDone">0</p></div>
  <div class="card"><p class="lbl">剩余</p><p class="val" id="cLeft">0</p></div>
  <div class="card"><p class="lbl">此前已发</p><p class="val" id="cOld">0</p></div>
</div>

<div class="hint"><b>用法（四步循环）：</b>
<ol>
<li>点 <b>下一个待发</b>（或每行的「打开并预填」），浏览器新标签打开该作者的 GitHub issue 页面，<b>标题和正文已经填好</b>。</li>
<li>确认无误 → 点 GitHub 页面的 <b>Submit new issue</b>（或 Create）。</li>
<li>回到本页 → 勾选左侧 <b>☑</b> 记账（也可在 GitHub 页面发出后直接在本页点该行「✔ 记已发」）。</li>
<li>重复。进度条会实时更新，随时知道「还剩多少」。</li>
</ol>
建议节奏：每次连发 10–20 条，别一次全发完；优先从排名靠前、涨幅大的开始。</div>

<div class="bar">
  <button class="btn primary" id="nextBtn">▶ 下一个待发</button>
  <button class="btn green" id="copyNext">⧉ 复制下一个的标题+正文</button>
  <button class="btn" id="exportBtn">⭳ 导出进度 JSON</button>
  <button class="btn" id="resetBtn">↺ 清空本轮记账</button>
  <span style="margin-left:auto;font-size:12px;color:var(--ink3)" id="pct"></span>
</div>

<table><thead><tr>
<th style="width:36px"></th><th>排名</th><th>插件</th><th>较昨日</th><th>Stars</th>
<th>作者</th><th>状态</th><th>操作</th>
</tr></thead><tbody>{{ROWS}}</tbody></table>

<div class="dl">
<b>发完之后：</b>如果之后给 token 补上了 Issues 写权限，跑一次
<code>python3 scripts/send_issues.py scan</code> 就能自动认领这些手动发的（正文里带了同一个标记），
再用 <code>python3 scripts/run_outreach.py --limit 15</code> 继续自动发剩下的，两者不会重复。
</div>
</div>
<div id="toast"></div>
<script>
const KEY='cybermap-manual-queue-v1';
// file:// 协议下 localStorage 可能抛 SecurityError —— 必须兜住，
// 否则整个脚本中断，统计卡片恒为 0，勾选也不记账。
const mem={};
function lsGet(k){try{return localStorage.getItem(k);}catch(e){return mem[k]||null;}}
function lsSet(k,v){try{localStorage.setItem(k,v);}catch(e){mem[k]=v;}}
let done={};
try{ done=JSON.parse(lsGet(KEY)||'{}')||{}; }
catch(e){ done={}; }
const rows=[...document.querySelectorAll('tbody tr')];
const total=rows.length;

function save(){lsSet(KEY,JSON.stringify(done));}
function toast(t){const e=document.getElementById('toast');e.textContent=t;e.classList.add('on');
  setTimeout(()=>e.classList.remove('on'),1600);}

function refresh(){
  let d=0, old=0, left=0;
  rows.forEach(r=>{
    const k=r.dataset.key;
    const is=!!done[k];
    const was=r.dataset.old==='1';
    r.classList.toggle('done',is);
    const box=r.querySelector('.chk');
    box.checked=is;
    const pill=r.querySelector('.pill');
    if(is){pill.textContent='本轮已发';pill.className='pill done';}
    else if(was){pill.textContent='此前已发';pill.className='pill old';}
    else {pill.textContent='待发';pill.className='pill';}
    if(is)d++;
    else if(was)old++;
    else left++;   // 真正还需要人工发出去的
  });
  document.getElementById('cTotal').textContent=total;
  document.getElementById('cDone').textContent=d;
  document.getElementById('cLeft').textContent=left;
  document.getElementById('cOld').textContent=old;
  document.getElementById('pct').textContent='本轮完成 '+d+' · 真正待发 '+left+' / '+total+'（'+
    (total?Math.round(d/total*100):0)+'%）';
  document.getElementById('total').textContent=total;
}

rows.forEach(r=>{
  const k=r.dataset.key;
  r.querySelector('.chk').addEventListener('change',e=>{
    if(e.target.checked){done[k]=new Date().toISOString();}
    else{delete done[k];}
    save();refresh();
  });
  const markBtn=r.querySelector('.mark');
  markBtn.addEventListener('click',()=>{
    done[k]=new Date().toISOString();save();refresh();toast('已记账 ✓');
  });
});

function nextPending(){
  // 跳过「此前已发」（scan 已认领的）和本轮已记账的
  return rows.find(r=>!done[r.dataset.key] && r.dataset.old!=='1');
}
document.getElementById('nextBtn').addEventListener('click',()=>{
  const r=nextPending();
  if(!r){toast('全部发完了 🎉');return;}
  window.open(r.dataset.url,'_blank');
  const t=r.querySelector('.p');t.scrollIntoView({block:'center',behavior:'smooth'});
});
document.getElementById('copyNext').addEventListener('click',async()=>{
  const r=nextPending();
  if(!r){toast('全部发完了 🎉');return;}
  const txt='标题：'+r.dataset.title+'\n\n正文：\n'+r.dataset.body;
  try{await navigator.clipboard.writeText(txt);toast('已复制标题+正文 ✓');}
  catch(e){toast('复制失败，请手动选中');}
});
document.getElementById('exportBtn').addEventListener('click',()=>{
  const blob=new Blob([JSON.stringify(done,null,2)],{type:'application/json'});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob);
  a.download='cybermap-manual-progress.json';
  a.click();
  toast('已导出 ✓');
});
document.getElementById('resetBtn').addEventListener('click',()=>{
  if(confirm('清空本轮记账？（不影响此前已发的记录）')){
    done={};save();refresh();toast('已清空');
  }
});
refresh();
</script></body></html>
"""


def main():
    si = import_send_issues()
    rows = build_rows(si)

    body = []
    for r in rows:
        repo = r["repo_path"]
        title = r["_title"]
        text = r["_body"]
        url = "https://github.com/%s/issues/new?title=%s&body=%s" % (
            repo, urllib.parse.quote(title), urllib.parse.quote(text))
        key = r["owner"].lower() + "|" + (r.get("plugin") or "")
        delta = r.get("rank_delta")
        if delta is None:
            dcell = "<span class='d muted'>-</span>"
        elif delta > 0:
            dcell = "<span class='up'>▲ %d</span>" % delta
        elif delta < 0:
            dcell = "<span class='down'>▼ %d</span>" % abs(delta)
        else:
            dcell = "<span class='d muted'>—</span>"
        old = "1" if r.get("_sent_before") else "0"
        body.append(
            "<tr data-key='{key}' data-old='{old}' data-url='{url}' "
            "data-title='{title}' data-body='{body}'>"
            "<td><label class='chkrow'><input type='checkbox' class='chk'></label></td>"
            "<td class='num'>{rank}</td>"
            "<td><div class='p'>{plugin}</div><div class='o'>{repo}</div></td>"
            "<td class='num'>{delta}</td>"
            "<td class='num'>{stars}</td>"
            "<td class='o'>{owner}</td>"
            "<td><span class='pill'>待发</span></td>"
            "<td class='acts'>"
            "<a class='btn' href='{url}' target='_blank' rel='noopener'>打开并预填</a>"
            "<button class='btn green mark'>✔ 记已发</button>"
            "</td></tr>".format(
                key=html.escape(key, quote=True),
                old=old,
                url=html.escape(url, quote=True),
                title=html.escape(title, quote=True),
                body=html.escape(text, quote=True),
                rank=r.get("rank") or "-",
                plugin=html.escape(str(r.get("plugin") or r.get("owner"))),
                repo=html.escape(repo),
                delta=dcell,
                stars=r.get("stars") or "-",
                owner=html.escape(str(r.get("owner"))),
            ))

    doc = TEMPLATE.replace("{{ROWS}}", "\n".join(body))
    with io.open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(doc)

    n_old = sum(1 for r in rows if r.get("_sent_before"))
    print("目标 %d 个（此前已发 %d，待发 %d）" % (len(rows), n_old, len(rows) - n_old))
    print("输出: %s" % OUT_HTML)


if __name__ == "__main__":
    main()
