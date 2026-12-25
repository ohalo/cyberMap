#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cyberMap · 公众号每日汇总图文生成器

读取 webstack.yml 里指定日期（默认最新收录日）的条目，复用 build_daily 的
分类/标签/证据解析，生成一篇可直接粘进公众号编辑器的图文稿：

    output/wechat/YYYY-MM-DD/
        post.html   正文（全 inline style，纯文字无外链图片）
        meta.json   标题、摘要、条目清单、生成时间
        cover.png   封面图（900x383）

设计约束
--------
* 零新增依赖：标准库 + 仓库已有的 PyYAML + Pillow。
* 零新增探测：证据只从 source/daily/verify.json 已有字段搬运，不联网。
* 幂等：同样输入产出同样字节（封面不写时间戳），可反复运行。
* 不改写任何现有产物，不进 git 默认 commit 列表。

用法
----
    python scripts/build_wechat_post.py [--repo PATH] [--date YYYY-MM-DD]
                                        [--site-url URL] [--force]
    python scripts/build_wechat_post.py --check

退出码：0 成功；1 参数/数据错误（stdout 输出 JSON 诊断）。
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError as exc:  # pragma: no cover
    print(json.dumps({"ok": False, "error": f"缺少 Pillow：{exc}"}, ensure_ascii=False))
    sys.exit(1)

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import build_daily as bd
except ImportError as exc:  # pragma: no cover
    print(json.dumps({"ok": False, "error": f"无法加载 build_daily：{exc}"}, ensure_ascii=False))
    sys.exit(1)


CST = timezone(timedelta(hours=8))
SITE_URL_DEFAULT = "https://cybermap.halo26812.eu.org"
OUT_REL = Path("output/wechat")

# 微信标题/摘要的字节上限（UTF-8），中文按 3 字节计。
MAX_TITLE_BYTES = 64
MAX_DIGEST_BYTES = 120

# 封面配色沿用站点赛博设计稿：VOID / SURFACE / EDGE / NEON-C / TEXT。
COVER_BG = "#05070B"
COVER_CARD = "#0B121B"
COVER_EDGE = "#12303F"
COVER_NEON = "#00E5FF"
COVER_TEXT = "#E6F5FF"
COVER_MUTED = "#7B93A8"


def fail(message: str) -> None:
    print(json.dumps({"ok": False, "error": message}, ensure_ascii=False))
    sys.exit(1)


def utf8_bytes(text: str) -> int:
    return len(text.encode("utf-8"))


def clip_bytes(text: str, limit: int) -> str:
    """按 UTF-8 字节裁剪，不切断多字节字符。"""
    out, used = [], 0
    for ch in text:
        size = utf8_bytes(ch)
        if used + size > limit:
            break
        out.append(ch)
        used += size
    return "".join(out)


def make_title(day: str, count: int) -> str:
    d = datetime.strptime(day, "%Y-%m-%d").date()
    title = f"{d.month}月{d.day}日 AI 新收录 {count} 条"
    if utf8_bytes(title) <= MAX_TITLE_BYTES:
        return title
    return clip_bytes(title, MAX_TITLE_BYTES)


def make_digest(items: list[dict], day: str, count: int) -> str:
    names = "、".join(item["name"].split("/")[-1] for item in items[:5])
    digest = f"{day} cyberMap 收录 {count} 条：{names}。"
    if utf8_bytes(digest) > MAX_DIGEST_BYTES:
        digest = clip_bytes(digest, MAX_DIGEST_BYTES - 1) + "…"
    return digest


def evidence_for(item: dict, verify: dict) -> dict:
    """只搬运 verify.json 现有字段；没有证据就返回空字典，绝不臆造。"""
    evidence = verify.get("evidence") or {}
    return evidence.get(bd.norm_url(item["url"])) or {}


def badge_text(ev: dict) -> str:
    bits = []
    if ev.get("verdict") == "pass":
        bits.append("已验证")
    stars = ev.get("stars")
    if isinstance(stars, (int, float)) and stars >= 0:
        bits.append(f"★ {bd.short_stars(stars)}")
    checked = ev.get("checked_at")
    if checked and isinstance(checked, str) and len(checked) >= 10:
        bits.append(f"核验 {checked[5:10]}")
    return " · ".join(bits)


def inline(text) -> str:
    """所有外部文本统一转义，避免破坏公众号编辑器 HTML。"""
    return html.escape(str(text if text is not None else ""), quote=True)


def pick_highlights(items: list[dict], verify: dict, limit: int = 3) -> list[dict]:
    """从当日条目里挑亮点：优先有 stars 证据的，按 stars 降序取前 limit 个。

    零臆造：只搬运 verify.json 的 stars/description，没有 stars 证据的条目
    不进亮点（避免"★ 0"或凭空排座次）。不足 limit 个时有几个算几个。
    """
    scored = []
    for item in items:
        ev = evidence_for(item, verify)
        stars = ev.get("stars")
        if isinstance(stars, (int, float)) and stars > 0:
            scored.append((stars, item))
    scored.sort(key=lambda x: -x[0])
    return [item for _, item in scored[:limit]]


def render_post(day: str, items: list[dict], verify: dict, site_url: str) -> str:
    """生成全 inline style 的正文；微信编辑器对 class/外链 CSS 不可靠。"""
    d = datetime.strptime(day, "%Y-%m-%d").date()
    weekday = bd.WEEKDAYS[d.weekday()]
    title = make_title(day, len(items))

    parts = [
        # 本地预览（http.server 不带 charset）靠这行保证中文不乱码；
        # 粘进公众号编辑器时 meta 会被自动忽略，不影响正文。
        '<meta charset="utf-8">',
        '<section style="margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,'
        "'PingFang SC','Microsoft YaHei',sans-serif;background:#FFFFFF;color:#1B2436;\">",
        '<section style="margin:0 0 20px;padding:20px 18px;background:#05070B;border-radius:12px;">',
        f'<p style="margin:0 0 8px;font-size:19px;line-height:1.4;font-weight:bold;color:{COVER_NEON};">{inline(title)}</p>',
        f'<p style="margin:0;font-size:13px;line-height:1.6;color:{COVER_MUTED};">'
        f'cyberMap 每日 AI 速递 · {d.year} 年 {d.month} 月 {d.day} 日 {weekday}</p>',
        '</section>',
        f'<p style="margin:0 0 18px;font-size:14px;line-height:1.8;color:#45526B;">'
        f'今天收录 <strong style="color:#4F46E5;">{len(items)}</strong> 个 AI 项目 / 工具 / 模型，'
        f'按类别整理如下。每条描述来自收录数据与公开信息，验证标记来自站点回执。</p>',
    ]

    # 今日亮点：按 stars 排序的 Top N 导读，给读者一个"为什么值得看"的钩子。
    highlights = pick_highlights(items, verify)
    if highlights:
        parts.append(
            '<section style="margin:22px 0 12px;padding:0 0 8px;border-bottom:1px solid #E3E9F2;">'
            '<p style="margin:0;font-size:15px;font-weight:bold;color:#1B2436;">今日亮点</p>'
            '</section>'
        )
        for hl in highlights:
            ev = evidence_for(hl, verify)
            stars_txt = f"★ {bd.short_stars(ev['stars'])}" if isinstance(ev.get("stars"), (int, float)) else ""
            parts.extend([
                '<section style="margin:0 0 10px;padding:12px 16px;border:1px solid #C7D7E8;'
                'border-left:3px solid #4F46E5;border-radius:8px;background:#FFFFFF;">',
                f'<p style="margin:0 0 6px;font-size:14px;line-height:1.5;font-weight:bold;color:#1B2436;">'
                f'{inline(hl["name"])}'
                f'{f"　{inline(stars_txt)}" if stars_txt else ""}</p>',
                f'<p style="margin:0;font-size:13px;line-height:1.7;color:#45526B;">'
                f'{inline(hl["description"])}</p>',
                '</section>',
            ])

    grouped: "OrderedDict[str, list[dict]]" = OrderedDict()
    for item in items:
        grouped.setdefault(item["label"], []).append(item)

    idx = 0
    for label, group in grouped.items():
        parts.append(
            '<section style="margin:26px 0 12px;padding:0 0 8px;border-bottom:1px solid #E3E9F2;">'
            f'<p style="margin:0;font-size:15px;font-weight:bold;color:#1B2436;">{inline(label)}</p>'
            '</section>'
        )
        for item in group:
            idx += 1
            ev = evidence_for(item, verify)
            badge = badge_text(ev)
            tags = " · ".join(item["tags"][:3])
            meta = " / ".join(x for x in (label, tags, badge) if x)
            parts.extend([
                '<section style="margin:0 0 14px;padding:14px 16px;border:1px solid #E3E9F2;'
                'border-left:3px solid #06B6D4;border-radius:8px;background:#F8FAFD;">',
                f'<p style="margin:0 0 8px;font-size:15px;line-height:1.5;font-weight:bold;color:#1B2436;">'
                f'{idx:02d} · {inline(item["name"])}</p>',
                f'<p style="margin:0 0 10px;font-size:14px;line-height:1.75;color:#45526B;">'
                f'{inline(item["description"])}</p>',
                f'<p style="margin:0 0 6px;font-size:12px;line-height:1.6;color:#6B7790;">{inline(meta)}</p>',
                f'<p style="margin:0;font-size:12px;line-height:1.6;color:#8B97AB;word-break:break-all;">'
                f'{inline(item["url"])}</p>',
                '</section>',
            ])

    parts.extend([
        '<section style="margin:28px 0 0;padding:16px 18px;background:#F4F7FC;border-radius:10px;">',
        '<p style="margin:0 0 6px;font-size:13px;line-height:1.7;color:#45526B;">'
        '完整收录、验证回执与每日更新请访问 cyberMap 每日速递。</p>',
        f'<p style="margin:0;font-size:12px;line-height:1.7;color:#6B7790;word-break:break-all;">'
        f'{inline(site_url)}/daily/</p>',
        '</section>',
        '</section>',
    ])
    return "\n".join(parts)


def load_font(size: int):
    """优先用 macOS 系统字体；缺失时退回 Pillow 默认字体。"""
    for path in (
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
    ):
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def render_cover(day: str, count: int) -> Image.Image:
    """900x383 封面图，纯本地绘制，不写时间戳，保证幂等。"""
    d = datetime.strptime(day, "%Y-%m-%d").date()
    img = Image.new("RGB", (900, 383), COVER_BG)
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle((36, 34, 864, 349), radius=18, fill=COVER_CARD, outline=COVER_EDGE, width=2)
    draw.rectangle((36, 34, 42, 349), fill=COVER_NEON)

    title_font = load_font(58)
    sub_font = load_font(26)
    tag_font = load_font(22)

    title = f"{d.month}月{d.day}日 AI 新收录"
    draw.text((80, 88), title, font=title_font, fill=COVER_TEXT)

    draw.rounded_rectangle((80, 184, 80 + 74 + len(str(count)) * 18, 244), radius=12, fill=COVER_NEON)
    draw.text((100, 196), f"{count} 条", font=sub_font, fill=COVER_BG)

    draw.text((80, 278), f"cyberMap · 每日 AI 速递 · {day}", font=tag_font, fill=COVER_MUTED)
    return img


def main() -> None:
    parser = argparse.ArgumentParser(description="生成公众号每日汇总图文稿")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--date", help="YYYY-MM-DD；默认取最新收录日")
    parser.add_argument("--site-url", default=SITE_URL_DEFAULT)
    parser.add_argument("--out", type=Path, help="输出根目录，默认 <repo>/output/wechat")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的稿件目录")
    parser.add_argument("--check", action="store_true", help="只输出诊断 JSON，不写文件")
    args = parser.parse_args()

    repo = args.repo.resolve()
    data_file = repo / bd.DATA_REL
    verify_file = repo / bd.VERIFY_REL

    try:
        entries, warnings = bd.load_entries(data_file)
    except (FileNotFoundError, ValueError) as exc:
        fail(str(exc))

    days, _undated = bd.group_by_day(entries)
    if not days:
        fail("webstack.yml 中没有带日期尾注的收录条目")

    day = args.date or days[0][0]
    try:
        datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        fail(f"--date 格式非法：{day}")

    items = dict(days).get(day, [])
    if not items:
        fail(f"{day} 没有收录条目")

    verify = bd.load_verify(verify_file)[0]
    out_dir = (args.out or (repo / OUT_REL)).resolve() / day
    if out_dir.exists() and any(out_dir.iterdir()) and not args.force and not args.check:
        fail(f"{out_dir} 已有稿件；加 --force 覆盖")

    title = make_title(day, len(items))
    digest = make_digest(items, day, len(items))
    highlights = pick_highlights(items, verify)
    post_html = render_post(day, items, verify, args.site_url)
    meta = {
        "ok": True,
        "date": day,
        "title": title,
        "digest": digest,
        "title_bytes": utf8_bytes(title),
        "digest_bytes": utf8_bytes(digest),
        "count": len(items),
        "site_url": args.site_url,
        "daily_url": f"{args.site_url}/daily/",
        "highlights": [
            {
                "name": h["name"],
                "url": h["url"],
                "stars": evidence_for(h, verify).get("stars"),
                "description": h["description"],
            }
            for h in highlights
        ],
        "items": [
            {
                "name": i["name"],
                "url": i["url"],
                "category": i["label"],
                "tags": i["tags"],
                "description": i["description"],
                "badge": badge_text(evidence_for(i, verify)),
            }
            for i in items
        ],
        "warnings": warnings,
        "generated_at": datetime.now(CST).replace(microsecond=0).isoformat(),
    }

    result = {
        "ok": True,
        "check_only": args.check,
        "date": day,
        "count": len(items),
        "title": title,
        "digest": digest,
        "out_dir": str(out_dir),
        "warnings": warnings,
    }
    if args.check:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "post.html").write_text(post_html + "\n", encoding="utf-8")
    (out_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    render_cover(day, len(items)).save(out_dir / "cover.png", format="PNG", optimize=True)

    today = datetime.now(CST).date().isoformat()
    if day != today:
        result["warnings"] = warnings + [f"稿件日期 {day} 不是今天 {today}，请确认是否为补发"]
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
