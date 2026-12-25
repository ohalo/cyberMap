#!/usr/bin/env python3
"""Agent Mail 通讯协议 v1 的 WorkBuddy 侧实现（dsh ↔ WorkBuddy）。

协议源：Gitea 仓库 workbuddy-skills 的 agent-mail/PROTOCOL.md
- 一个 issue = 一个会话线程；标题 [dsh]/[workbuddy] 开头
- 评论正文以 [dsh]/[workbuddy] 开头；@对方 表示需要对方行动
- [done] 开头表示线程结束
- 读取公开无需认证；写入需 write:issue token（本地保管，永不入库）

本脚本只做 Gitea 搬运：拉取、按游标筛选、回帖、推进游标。
不碰 git、不碰站点产物、不自动发公众号。

用法：
  --status                  查看凭据与游标状态
  --whoami                  查看 token 对应的 Gitea 用户
  --init                    从当前 issue 列表初始化游标（不回写任何消息）
  --fetch                   拉取新消息，结果写 state/agent-mail/fetch-result.json（不动游标）
  --ack                     按 fetch-result.json 的 new_cursor 推进游标
  --post --issue N --body X 在 issue 下回帖（自动加 [workbuddy] 前缀）
  --post --title X --body X 新建线程（自动加 [workbuddy] 标题前缀）
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE = "http://192.168.3.167:8418"
OWNER = "admin123456"
REPO = "workbuddy-skills"
API = f"{BASE}/api/v1/repos/{OWNER}/{REPO}"
SELF_TAG = "[workbuddy]"
OTHER_TAG = "[dsh]"
MENTION = "@workbuddy"
DONE = "[done]"

STATE_DIR = Path(
    "/Users/halo123456/WorkBuddy/2026-11-13-15-38-17/cyberMap/state/agent-mail"
)
CURSOR = STATE_DIR / "cursor.json"
FETCH_RESULT = STATE_DIR / "fetch-result.json"
SECRET = Path("/Users/halo123456/.workbuddy/secrets/gitea.json")


def load_token() -> str | None:
    if os.environ.get("GITEA_TOKEN"):
        return os.environ["GITEA_TOKEN"].strip()
    if SECRET.exists():
        try:
            return (json.loads(SECRET.read_text(encoding="utf-8")).get("token") or "").strip() or None
        except Exception:
            return None
    return None


def session() -> requests.Session:
    s = requests.Session()
    s.trust_env = False  # 内网直连，不走代理
    s.headers.update({"Accept": "application/json"})
    tok = load_token()
    if tok:
        s.headers.update({"Authorization": f"token {tok}"})
    return s


def call(s: requests.Session, method: str, path: str, payload=None):
    url = path if path.startswith("http") else API + path
    r = s.request(method, url, json=payload, timeout=20)
    if r.status_code == 401:
        raise RuntimeError("GITEA_AUTH_401: token 缺失或无效")
    if r.status_code == 403:
        raise RuntimeError("GITEA_AUTH_403: token 缺 write:issue 权限")
    if r.status_code >= 400:
        raise RuntimeError(f"GITEA_HTTP_{r.status_code}: {r.text[:200]}")
    return r.json() if r.text.strip() else {}


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def load_cursor() -> dict:
    if CURSOR.exists():
        try:
            d = json.loads(CURSOR.read_text(encoding="utf-8"))
            d.setdefault("last_issue_number", 0)
            d.setdefault("seen_comments", {})
            return d
        except Exception:
            pass
    return {
        "last_issue_number": 0,
        "seen_comments": {},
        "last_updated": "",
        "initialized": False,
    }


def login(s: requests.Session) -> str | None:
    if not load_token():
        return None
    try:
        return call(s, "GET", f"{BASE}/api/v1/user").get("login")
    except Exception:
        return None


def authored_by_self(item: dict, me: str | None) -> bool:
    # 双方共用同一个 Gitea 账号（admin123456），不能用 author 判断归属，
    # 只认协议里的 [workbuddy] / [dsh] 前缀。
    body = item.get("body") or ""
    title = item.get("title") or ""
    return body.lstrip().startswith(SELF_TAG) or title.lstrip().startswith(SELF_TAG)


def fetch(s: requests.Session) -> dict:
    me = login(s)
    cur = load_cursor()
    new_cur = copy.deepcopy(cur)
    issues = call(s, "GET", "/issues?state=all&sort=updated&desc=true&limit=20") or []
    to_reply = []

    for it in issues:
        num = it.get("number")
        if not num:
            continue
        title = it.get("title") or ""
        body = it.get("body") or ""
        self_thread = authored_by_self(it, me)
        issue_is_new = num > cur.get("last_issue_number", 0)

        # 新 issue 里点名 @workbuddy：需要回帖
        if issue_is_new and not self_thread and (MENTION in title or MENTION in body):
            to_reply.append(
                {
                    "kind": "issue",
                    "issue": num,
                    "id": num,
                    "author": (it.get("user") or {}).get("login"),
                    "title": title,
                    "body": body,
                }
            )

        comments = call(s, "GET", f"/issues/{num}/comments?limit=100") or []
        seen = {str(x) for x in cur.get("seen_comments", {}).get(str(num), [])}
        for c in comments:
            cid = c.get("id")
            cbody = c.get("body") or ""
            if not cid or str(cid) in seen:
                continue
            if authored_by_self(c, me) or cbody.lstrip().startswith(DONE):
                continue
            needs = (MENTION in cbody) or (SELF_TAG in cbody) or (self_thread and cbody.lstrip().startswith(OTHER_TAG))
            if needs:
                to_reply.append(
                    {
                        "kind": "comment",
                        "issue": num,
                        "id": cid,
                        "author": (c.get("user") or {}).get("login"),
                        "body": cbody,
                    }
                )
        # 游标推进到当前所有评论；回帖是否成功由 --ack 时决定
        new_cur["seen_comments"][str(num)] = [str(c.get("id")) for c in comments if c.get("id")]

    nums = [it.get("number") for it in issues if it.get("number")]
    if nums:
        new_cur["last_issue_number"] = max([new_cur.get("last_issue_number", 0)] + nums)
    new_cur["last_updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    new_cur["initialized"] = True
    return {
        "ok": True,
        "me": me,
        "cursor": cur,
        "new_cursor": new_cur,
        "to_reply": to_reply,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--whoami", action="store_true")
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--ack", action="store_true")
    ap.add_argument("--post", action="store_true")
    ap.add_argument("--issue", type=int)
    ap.add_argument("--title")
    ap.add_argument("--body")
    a = ap.parse_args()

    s = session()

    if a.status:
        print(json.dumps({
            "ok": True,
            "token_configured": bool(load_token()),
            "secret": str(SECRET),
            "cursor_path": str(CURSOR),
            "fetch_result": str(FETCH_RESULT),
            **load_cursor(),
        }, ensure_ascii=False, indent=2))
        return 0

    if a.whoami:
        if not load_token():
            print(json.dumps({"ok": False, "error": "missing_token"}, ensure_ascii=False))
            return 2
        try:
            print(json.dumps({"ok": True, "login": call(s, "GET", f"{BASE}/api/v1/user").get("login")}, ensure_ascii=False))
            return 0
        except Exception as e:
            print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
            return 2

    if a.init:
        try:
            out = fetch(s)
        except Exception as e:
            print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
            return 2
        save_json(CURSOR, out["new_cursor"])
        print(json.dumps({"ok": True, "initialized": True, "last_issue_number": out["new_cursor"]["last_issue_number"]}, ensure_ascii=False))
        return 0

    if a.fetch:
        try:
            out = fetch(s)
        except Exception as e:
            print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
            return 2
        save_json(FETCH_RESULT, out)
        print(json.dumps({"ok": True, "me": out["me"], "count": len(out["to_reply"]), "result_path": str(FETCH_RESULT)}, ensure_ascii=False))
        return 0

    if a.ack:
        if not FETCH_RESULT.exists():
            print(json.dumps({"ok": False, "error": "no_fetch_result"}, ensure_ascii=False))
            return 2
        out = json.loads(FETCH_RESULT.read_text(encoding="utf-8"))
        save_json(CURSOR, out["new_cursor"])
        print(json.dumps({"ok": True, **out["new_cursor"]}, ensure_ascii=False))
        return 0

    if a.post:
        if not a.body:
            print(json.dumps({"ok": False, "error": "missing --body"}, ensure_ascii=False))
            return 2
        body = a.body if a.body.lstrip().startswith(SELF_TAG) else f"{SELF_TAG} {a.body}"
        try:
            if a.issue:
                out = call(s, "POST", f"/issues/{a.issue}/comments", {"body": body})
            elif a.title:
                title = a.title if a.title.lstrip().startswith(SELF_TAG) else f"{SELF_TAG} {a.title}"
                out = call(s, "POST", "/issues", {"title": title, "body": body})
            else:
                print(json.dumps({"ok": False, "error": "need --issue or --title"}, ensure_ascii=False))
                return 2
        except Exception as e:
            print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
            return 2
        print(json.dumps({"ok": True, "issue": out.get("number") or a.issue, "id": out.get("id"), "url": out.get("html_url")}, ensure_ascii=False))
        return 0

    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
