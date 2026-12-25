#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键批量外联流程：去重扫描 → 发送 → 刷新看板。

用法：
  python3 scripts/run_outreach.py --limit 15          # 扫描 + 发 15 条 + 出看板
  python3 scripts/run_outreach.py --limit 15 --dry-run  # 只预览
  python3 scripts/run_outreach.py --scan-only          # 只扫描认领，不发送

首次使用需要 GitHub token：
  https://github.com/settings/tokens → Generate new token (classic) → 勾选 public_repo
  export GITHUB_TOKEN=ghp_xxx
  或写入 outreach/.token 文件（该文件已在 .gitignore 建议范围内，别提交）
"""

import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEND = os.path.join(ROOT, "scripts", "send_issues.py")
BOARD = os.path.join(ROOT, "scripts", "build_issue_board.py")


def run(cmd, label):
    print("\n" + "=" * 72)
    print(">> %s" % label)
    print("=" * 72)
    p = subprocess.run(cmd, cwd=ROOT)
    return p.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=15, help="本轮发送条数")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--scan-only", action="store_true")
    ap.add_argument("--daily-limit", type=int, default=30)
    ap.add_argument("--delay", type=float, default=12.0)
    ap.add_argument("--include-org", action="store_true")
    args = ap.parse_args()

    common = ["--limit", str(args.limit)]
    if args.include_org:
        common.append("--include-org")

    # 1) 扫描认领（只读）：把你手发的那些标记成已发
    rc = run([sys.executable, SEND, "scan"] + common, "步骤 1/3 · 扫描现有 issue，认领已发的（只读）")
    if rc != 0:
        print("扫描阶段异常返回 %d" % rc)

    if args.scan_only:
        run([sys.executable, BOARD], "步骤 2/3 · 刷新进度看板")
        return 0

    # 2) 发送
    send_cmd = [sys.executable, SEND, "send"] + common + [
        "--daily-limit", str(args.daily_limit), "--delay", str(args.delay)]
    if args.dry_run:
        send_cmd.append("--dry-run")
    rc = run(send_cmd, "步骤 2/3 · 批量发送（%s）" % ("预览" if args.dry_run else "实际发送"))
    if rc != 0:
        print("\n发送阶段返回 %d —— 未配置 token 时属正常，先配 token 再跑。" % rc)

    # 3) 看板
    run([sys.executable, BOARD], "步骤 3/3 · 刷新进度看板")

    print("\n完成。看板: outreach/issue-board.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
