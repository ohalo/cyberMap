#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cyberMap · 公众号草稿自动入库（个人主体号可用）

个人主体公众号的发布类接口（freepublish/submit、message/mass）自 2025-07 起被
回收，但草稿箱接口（draft/add、draft/batchget）仍可用。本脚本负责把
build_wechat_post.py 生成的图文稿通过官方 API 写入草稿箱，人工只需在后台点发表。

凭据读取顺序：
    1. 环境变量 WECHAT_APPID / WECHAT_APPSECRET
    2. ~/.workbuddy/secrets/wechat.json  {"appid": "...", "appsecret": "..."}

用法
----
    python scripts/wechat_draft_api.py --repo PATH --date YYYY-MM-DD
    python scripts/wechat_draft_api.py --check        # 只校验凭据与稿件，不联网
    python scripts/wechat_draft_api.py --dry-run      # 联网取 token，但不建草稿

退出码：0 成功；1 参数/数据错误；2 凭据缺失；3 接口错误。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

CST = timezone(timedelta(hours=8))
API_BASE = "https://api.weixin.qq.com/cgi-bin"
CRED_FILE = Path.home() / ".workbuddy/secrets/wechat.json"
STATE_REL = Path("state/wechat")
TOKEN_CACHE = "token.json"
DRAFT_LOG = "drafts.json"
MAX_RETRY = 3


def emit(obj: dict, code: int = 0) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))
    sys.exit(code)


def load_credentials() -> tuple[str, str]:
    appid = os.environ.get("WECHAT_APPID", "").strip()
    secret = os.environ.get("WECHAT_APPSECRET", "").strip()
    if appid and secret:
        return appid, secret
    if CRED_FILE.is_file():
        try:
            data = json.loads(CRED_FILE.read_text(encoding="utf-8"))
            appid = str(data.get("appid") or "").strip()
            secret = str(data.get("appsecret") or "").strip()
            if appid and secret:
                return appid, secret
        except (OSError, json.JSONDecodeError):
            pass
    emit({
        "ok": False,
        "error": "缺少公众号凭据：设置 WECHAT_APPID / WECHAT_APPSECRET，"
                 f"或写入 {CRED_FILE}",
        "error_code": "missing_credentials",
    }, 2)


def api_get(url: str) -> dict:
    for attempt in range(MAX_RETRY):
        try:
            with urllib.request.urlopen(url, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("errcode") not in (None, 0):
                emit({
                    "ok": False, "error": "微信接口返回错误", "api": url.split("?")[0],
                    "errcode": data.get("errcode"), "errmsg": data.get("errmsg"),
                }, 3)
            return data
        except Exception as exc:
            if attempt == MAX_RETRY - 1:
                emit({"ok": False, "error": f"请求失败：{exc}", "api": url.split("?")[0]}, 3)
            time.sleep(2 ** attempt)
    return {}


def api_post(url: str, payload: dict) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    for attempt in range(MAX_RETRY):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("errcode") not in (None, 0):
                emit({
                    "ok": False, "error": "微信接口返回错误", "api": url.split("?")[0],
                    "errcode": data.get("errcode"), "errmsg": data.get("errmsg"),
                }, 3)
            return data
        except Exception as exc:
            if attempt == MAX_RETRY - 1:
                emit({"ok": False, "error": f"请求失败：{exc}", "api": url.split("?")[0]}, 3)
            time.sleep(2 ** attempt)
    return {}


def upload_image(token: str, path: Path) -> str:
    """上传永久图片素材，返回 media_id（用作封面 thumb_media_id）。"""
    boundary = "----cyberMapBoundary" + uuid.uuid4().hex
    payload = path.read_bytes()
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="media"; filename="{path.name}"\r\n'
        "Content-Type: image/png\r\n\r\n"
    ).encode("utf-8") + payload + f"\r\n--{boundary}--\r\n".encode("utf-8")
    url = f"{API_BASE}/material/add_material?access_token={token}&type=image"
    req = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("errcode") not in (None, 0):
        emit({
            "ok": False, "error": "封面上传失败", "errcode": data.get("errcode"),
            "errmsg": data.get("errmsg"),
        }, 3)
    media_id = data.get("media_id")
    if not media_id:
        emit({"ok": False, "error": "封面上传未返回 media_id", "response": data}, 3)
    return str(media_id)


def get_token(appid: str, secret: str, state_dir: Path, force: bool = False) -> str:
    cache = state_dir / TOKEN_CACHE
    if not force and cache.is_file():
        try:
            data = json.loads(cache.read_text(encoding="utf-8"))
            expire_at = float(data.get("expire_at", 0))
            if data.get("access_token") and expire_at > time.time() + 120:
                return str(data["access_token"])
        except (OSError, json.JSONDecodeError, ValueError):
            pass
    url = (
        f"{API_BASE}/token?grant_type=client_credential"
        f"&appid={urllib.parse.quote(appid)}&secret={urllib.parse.quote(secret)}"
    )
    data = api_get(url)
    token = data.get("access_token")
    if not token:
        emit({"ok": False, "error": "获取 access_token 失败", "response": data}, 3)
    state_dir.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({
        "access_token": token,
        "expire_at": time.time() + int(data.get("expires_in", 7200)),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return str(token)


def main() -> None:
    parser = argparse.ArgumentParser(description="公众号图文自动入草稿箱")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--date", help="YYYY-MM-DD；默认今天")
    parser.add_argument("--check", action="store_true", help="只校验凭据与稿件")
    parser.add_argument("--dry-run", action="store_true", help="联网取 token 但不建草稿")
    parser.add_argument("--refresh-token", action="store_true", help="强制刷新 access_token")
    args = parser.parse_args()

    repo = args.repo.resolve()
    day = args.date or datetime.now(CST).date().isoformat()
    post_dir = repo / "output/wechat" / day
    meta_file = post_dir / "meta.json"
    post_file = post_dir / "post.html"
    cover_file = post_dir / "cover.png"

    missing = [str(p) for p in (meta_file, post_file, cover_file) if not p.is_file()]
    if missing:
        emit({"ok": False, "error": "稿件不完整，先运行 build_wechat_post.py", "missing": missing}, 1)

    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    appid, secret = load_credentials()

    if args.check:
        emit({
            "ok": True, "check_only": True, "date": day, "appid": appid[:6] + "***",
            "title": meta.get("title"), "title_bytes": meta.get("title_bytes"),
            "digest_bytes": meta.get("digest_bytes"), "count": meta.get("count"),
            "post_bytes": post_file.stat().st_size, "cover_bytes": cover_file.stat().st_size,
        })

    state_dir = repo / STATE_REL
    log_file = state_dir / DRAFT_LOG
    if log_file.is_file():
        try:
            log = json.loads(log_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            log = {}
    else:
        log = {}
    if day in log and not args.dry_run:
        emit({
            "ok": True, "skipped": True, "reason": "该日期草稿已入库",
            "date": day, "draft": log[day],
        })

    token = get_token(appid, secret, state_dir, force=args.refresh_token)
    if args.dry_run:
        emit({"ok": True, "dry_run": True, "token_ok": True, "date": day})

    thumb_media_id = upload_image(token, cover_file)
    content = post_file.read_text(encoding="utf-8")
    # 公众号 content 不接受 <meta>，剔除本地预览用的 charset 声明。
    content = content.replace('<meta charset="utf-8">\n', "")

    article = {
        "title": meta["title"],
        "author": "cyberMap",
        "digest": meta["digest"],
        "content": content,
        "content_source_url": meta.get("daily_url", ""),
        "thumb_media_id": thumb_media_id,
        "show_cover_pic": 1,
        "need_open_comment": 0,
        "only_fans_can_comment": False,
    }
    result = api_post(f"{API_BASE}/draft/add?access_token={token}", {"articles": [article]})
    media_id = result.get("media_id")
    if not media_id:
        emit({"ok": False, "error": "建草稿未返回 media_id", "response": result}, 3)

    state_dir.mkdir(parents=True, exist_ok=True)
    log[day] = {
        "media_id": media_id,
        "title": meta["title"],
        "count": meta.get("count"),
        "created_at": datetime.now(CST).replace(microsecond=0).isoformat(),
        "status": "draft_ready",
    }
    log_file.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    emit({
        "ok": True, "date": day, "media_id": media_id, "title": meta["title"],
        "count": meta.get("count"),
        "next_step": "打开公众号后台 → 内容管理 → 草稿箱 → 确认排版后点发表",
        "published": False,
    })


if __name__ == "__main__":
    main()
