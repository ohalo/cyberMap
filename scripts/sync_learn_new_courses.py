#!/usr/bin/env python3
"""把两个 AI 学习课件同步为 /learn/ 下的 docsify 课件：

1. microsoft/ai-agents-for-beginners 的 zh-CN 18 课（翻译目录），正文图片走 jsdelivr CDN 外链；
2. ohalo/GPTraining 的 README.md + REPORT.md 两篇长文 + 12 张 PNG 本地镜像。

用法：
    python scripts/sync_learn_new_courses.py --check           # 只从 GitHub 拉取校验，不写盘
    python scripts/sync_learn_new_courses.py --only ai-agents  # 只同步某一个
    python scripts/sync_learn_new_courses.py                   # 全量同步

设计（与 sync_learn_llm_master.py 同构）：
- 全程标准库、原子写入、可重复执行（内容相同则跳过）；
- docs/ 下 md 的相对链接重写为从课件根出发的路径（docsify 按站点根解析）；
- 交互应用目录（GPTraining/app、server.py 等）不镜像——静态 docsify 跑不了动态后端；
- index.html（docsify 壳）为独立模板，不由本脚本覆盖。
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import sys
import time
import urllib.request
from pathlib import Path

REPO_DEFAULT = Path(__file__).resolve().parents[1]

AI_COURSE = "ai-agents-beginners"
AI_REPO = "microsoft/ai-agents-for-beginners"
AI_TRANS_ROOT = "translations/zh-CN"
AI_CDN = "https://cdn.jsdelivr.net/gh/microsoft/ai-agents-for-beginners@main"
AI_LESSONS = [
    "00-course-setup", "01-intro-to-ai-agents", "02-explore-agentic-frameworks",
    "03-agentic-design-patterns", "04-tool-use", "05-agentic-rag",
    "06-building-trustworthy-agents", "07-planning-design", "08-multi-agent",
    "09-metacognition", "10-ai-agents-production", "11-agentic-protocols",
    "12-context-engineering", "13-agent-memory", "14-microsoft-agent-framework",
    "15-browser-use", "16-deploying-scalable-agents", "17-creating-local-ai-agents",
    "18-securing-ai-agents",
]
# 课程中文标题（docsify 侧栏用，人工确认，不臆造）
AI_TITLES = [
    "00 课程准备与环境配置", "01 AI 智能体简介与应用场景", "02 探索智能体框架",
    "03 智能体设计模式", "04 工具使用", "05 智能体 RAG",
    "06 构建可信智能体", "07 规划与设计", "08 多智能体",
    "09 元认知", "10 生产环境中的 AI 智能体", "11 智能体协议",
    "12 上下文工程", "13 智能体记忆", "14 Microsoft Agent Framework",
    "15 浏览器使用", "16 部署可扩展智能体", "17 创建本地 AI 智能体",
    "18 智能体安全",
]

GP_COURSE = "gp-training"
GP_REPO = "ohalo/GPTraining"
GP_MD = ["README.md", "REPORT.md"]
GP_ASSETS = [
    "docs/figures/01_training_curve.png", "docs/figures/02_math_timelines.png",
    "screenshots/training-done.png", "screenshots/training-idle.png",
    "screenshots/training-mid.png", "screenshots/lesson1-data.png",
    "screenshots/lesson1-data-sample2.png", "screenshots/lesson4-first-citizen.png",
    "screenshots/lesson4-romeo.png", "screenshots/lesson5-calculator-84.png",
    "screenshots/lesson5-calculator-840.png", "screenshots/lesson5-scale.png",
]

UA = {"User-Agent": "cybermap-daily/1.0"}
LINK_RE = re.compile(r"(\[[^\]]*\]\()([^)]+)(\))")

# tarball 缓存：一次下载解压到内存，绕开 API 配额与 raw 超时（按 repo 懒加载）
_TARBALLS: dict[str, dict[str, bytes]] = {}


def load_tarball(repo: str) -> dict[str, bytes]:
    """下载仓库 main 分支 tarball，返回 {相对路径: 字节}。整仓一次请求。"""
    import io
    import tarfile
    if repo in _TARBALLS:
        return _TARBALLS[repo]
    url = f"https://codeload.github.com/{repo}/tar.gz/refs/heads/main"
    last = None
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=90) as resp:
                blob = resp.read()
            files: dict[str, bytes] = {}
            with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
                for member in tf.getmembers():
                    if member.isfile():
                        # tarball 顶层为 <repo>-main/
                        rel = member.name.split("/", 1)[-1] if "/" in member.name else member.name
                        f = tf.extractfile(member)
                        if f:
                            files[rel] = f.read()
            _TARBALLS[repo] = files
            return files
        except Exception as e:  # noqa: BLE001
            last = e
            if i < 2:
                time.sleep(1.5)
    raise RuntimeError(f"tarball 下载失败 {repo}: {last}")


def tb_get(repo: str, path: str) -> bytes | None:
    return load_tarball(repo).get(path)


def fetch_text(path: str, *, repo: str, raw: bool = True, tries: int = 4) -> str:
    """优先从 tarball 取；缺失再回退 raw / API contents。"""
    hit = tb_get(repo, path)
    if hit is not None:
        return hit.decode("utf-8", "replace")
    if raw:
        url = f"https://raw.githubusercontent.com/{repo}/main/{path}"
    else:
        url = f"https://api.github.com/repos/{repo}/contents/{path}"
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = resp.read()
            if raw:
                return data.decode("utf-8", "replace")
            obj = json.loads(data)
            import base64
            return base64.b64decode(obj["content"]).decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001 - 网络抖动重试
            last = e
            if i < tries - 1:
                time.sleep(1.2 * (i + 1))
    raise RuntimeError(f"拉取失败 {path}: {last}")


def fetch_bytes(path: str, *, repo: str, tries: int = 3) -> bytes:
    """图片优先从 tarball 取；缺失再回退 API contents / raw。"""
    import base64
    hit = tb_get(repo, path)
    if hit is not None:
        return hit
    raw_url = f"https://raw.githubusercontent.com/{repo}/main/{path}"
    api_url = f"https://api.github.com/repos/{repo}/contents/{path}"
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                api_url, headers={**UA, "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                obj = json.loads(resp.read())
            return base64.b64decode(obj["content"])
        except Exception as e:  # noqa: BLE001
            last = e
            if i < tries - 1:
                time.sleep(0.8)
    for i in range(tries):  # API 全失败 -> raw 兜底
        try:
            req = urllib.request.Request(raw_url, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as resp:
                return resp.read()
        except Exception as e:  # noqa: BLE001
            last = e
            if i < tries - 1:
                time.sleep(0.8)
    raise RuntimeError(f"拉取图片失败 {path}: {last}")


def atomic_write(path: Path, data: bytes | str) -> bool:
    """内容相同则跳过，返回是否写入。"""
    raw = data if isinstance(data, bytes) else data.encode("utf-8")
    if path.exists() and path.read_bytes() == raw:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(raw)
    os.replace(tmp, path)
    return True


def rewrite_ai_links(text: str, lesson: str) -> str:
    """ai-agents 正文：图片走 CDN 外链，课间链接改为 docsify 根路径，其余相对路径转 GitHub 外链。

    课文位于上游 translations/zh-CN/<lesson>/README.md，正文相对链接以该目录为基准：
    - ../<lesson>/README.md          -> docs/<lesson>/README.md（镜像内的课间跳转）
    - ../../../translated_images/... -> jsdelivr CDN 绝对地址
    - 任何解析到仓库外的（requirements.txt / tests / .github / code-samples 等）
                                     -> 上游 GitHub blob/tree 外链，避免生成 docs/../../../ 断链
    """
    base = f"{AI_TRANS_ROOT}/{lesson}"  # 真实的课文目录，用于正确消解 ..
    def repl(m: re.Match) -> str:
        href = m.group(2).strip()
        if href.startswith(("http://", "https://", "#", "mailto:", "data:", "//")):
            return m.group(0)
        path, hash_mark, anchor = href.partition("#")
        low = path.lower()
        # 1) 翻译图片 -> 本地镜像，与课文同目录、纯文件名引用（docsify 对裸文件名
        #    一定按当前 md 目录解析，最稳妥；图片按引用课分别落地）
        if "translated_images" in low:
            fname = posixpath.basename(path)
            new = fname
        else:
            # 以课文所在目录为基准规范化（.. 正确回退）
            resolved = posixpath.normpath(posixpath.join(base, path))
            parts = resolved.split("/")
            if (len(parts) >= 4 and parts[0] == "translations" and parts[1] == "zh-CN"
                    and parts[2] in AI_LESSONS and parts[-1].lower() == "readme.md"):
                # 课间 README 跳转 -> docs/<lesson>/README.md
                new = "docs/" + parts[2] + "/README.md"
            elif resolved.startswith("../"):
                # 回溯超出仓库根，按清理后的相对路径指回上游仓库
                cleaned = posixpath.normpath(path).replace("../", "").lstrip("/")
                new = f"https://github.com/{AI_REPO}/blob/main/{cleaned}"
            else:
                # 仓库内非课文文件（code-samples / requirements / tests / .github 等）
                target = resolved
                # 目录型链接（如 translations/zh-CN/02-explore-agentic-frameworks）补 README.md，
                # 避免 GitHub blob 指向目录而 404
                if any(target == f"{AI_TRANS_ROOT}/{l}" or target == l for l in AI_LESSONS):
                    target = target + "/README.md"
                new = f"https://github.com/{AI_REPO}/blob/main/{target}"
        if hash_mark:
            new += "#" + anchor
        return m.group(1) + new + m.group(3)
    return LINK_RE.sub(repl, text)


def rewrite_gp_links(text: str) -> str:
    """GPTraining 正文：图片指向本地 docs/assets，应用代码指向原仓库外链。"""
    def repl(m: re.Match) -> str:
        href = m.group(2).strip()
        if href.startswith(("http://", "https://", "#", "mailto:", "data:", "//")):
            return m.group(0)
        path, hash_mark, anchor = href.partition("#")
        fname = posixpath.basename(path)
        low = path.lower()
        if low.endswith((".png", ".jpg", ".jpeg", ".webp", ".svg")):
            # 图片与 md 同目录（docs/），裸文件名引用
            new = fname
        elif fname.lower() in ("readme.md", "report.md"):
            new = "docs/" + fname
        elif any(k in low for k in ("results/", "runs/", "screenshots/", "docs/figures/")):
            new = f"https://github.com/{GP_REPO}/tree/main/{path}"
        else:
            new = f"https://github.com/{GP_REPO}/blob/main/{path}"
        if hash_mark:
            new += "#" + anchor
        return m.group(1) + new + m.group(3)
    return LINK_RE.sub(repl, text)


def docsify_shell(name: str, repo: str, desc: str, storage_key: str, placeholder: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <title>{name} · cyberMap 学习中心</title>
  <meta http-equiv="X-UA-Compatible" content="IE=edge,chrome=1">
  <meta name="description" content="{desc}">
  <meta name="viewport" content="width=device-width, user-scalable=no, initial-scale=1.0, maximum-scale=1.0, minimum-scale=1.0">
  <link rel="stylesheet" href="//cdn.jsdelivr.net/npm/docsify@4/lib/themes/vue.css">
  <style>
    :root {{ --theme-color:#2563eb; --dark-bg:#0b121b; --dark-text:#d6e4f0;
      --dark-sidebar:#0b121b; --dark-code-bg:#16202d; --dark-border:#1d3a4d; }}
    body.dark-mode {{ background:var(--dark-bg); color:var(--dark-text); }}
    body.dark-mode .sidebar {{ background:var(--dark-sidebar); color:var(--dark-text); border-right:1px solid var(--dark-border); }}
    body.dark-mode .sidebar-nav li a {{ color:#9bb2c4; }}
    body.dark-mode .sidebar-nav li.active > a {{ color:#00e5ff; border-right:2px solid #00e5ff; }}
    body.dark-mode .markdown-section {{ color:var(--dark-text); }}
    body.dark-mode .markdown-section h1,body.dark-mode .markdown-section h2,
    body.dark-mode .markdown-section h3,body.dark-mode .markdown-section h4 {{ color:#e6f5ff; border-bottom-color:var(--dark-border); }}
    body.dark-mode .markdown-section p,body.dark-mode .markdown-section li {{ color:var(--dark-text); }}
    body.dark-mode .markdown-section code {{ background:var(--dark-code-bg); color:#ff8fbe; }}
    body.dark-mode .markdown-section pre {{ background:var(--dark-code-bg) !important; }}
    body.dark-mode .markdown-section table th,body.dark-mode .markdown-section table td {{ border-color:var(--dark-border); }}
    body.dark-mode .markdown-section blockquote {{ border-left-color:#00e5ff; color:#9bb2c4; }}
    body.dark-mode .markdown-section a,body.dark-mode .app-name-link {{ color:#00e5ff; }}
    .sidebar-toggle-btn {{ padding:10px 14px; margin:0 0 12px; text-align:center; font-size:13px;
      color:#fff; background:var(--theme-color); border-radius:4px; cursor:pointer; user-select:none; }}
    .sidebar-toggle-btn:hover {{ background:#1d4ed8; }}
  </style>
</head>
<body>
  <div id="app"></div>
  <script>
    window.$docsify = {{
      name: '{name}', nameLink: '#/', repo: '{repo}',
      loadSidebar: true, subMaxLevel: 2, maxLevel: 4, auto2top: true,
      homepage: 'README.md',
      search: {{ paths: 'auto', placeholder: '{placeholder}', noData: '没有找到结果', depth: 3 }},
      pagination: {{ previousText: '上一篇', nextText: '下一篇', crossChapter: false }},
      copyCode: {{ buttonText: '复制', successText: '已复制' }},
      plugins: [function (hook) {{
        hook.doneEach(function () {{
          var sidebar = document.querySelector('.sidebar-nav');
          if (!sidebar || document.querySelector('.sidebar-toggle-btn')) return;
          var btn = document.createElement('div'); btn.className = 'sidebar-toggle-btn';
          var saved = localStorage.getItem('{storage_key}');
          if (saved === 'dark') {{ document.body.classList.add('dark-mode'); btn.textContent = '切换到浅色'; }}
          else {{ btn.textContent = '切换到深色'; }}
          btn.onclick = function () {{
            var dark = document.body.classList.toggle('dark-mode');
            localStorage.setItem('{storage_key}', dark ? 'dark' : 'light');
            btn.textContent = dark ? '切换到浅色' : '切换到深色';
          }};
          sidebar.insertBefore(btn, sidebar.firstChild);
        }});
      }}]
    }};
  </script>
  <script src="//cdn.jsdelivr.net/npm/docsify@4/lib/docsify.min.js"></script>
  <script src="//cdn.jsdelivr.net/npm/docsify@4/lib/plugins/search.min.js"></script>
  <script src="//cdn.jsdelivr.net/npm/docsify-pagination@2/dist/docsify-pagination.min.js"></script>
  <script src="//cdn.jsdelivr.net/npm/docsify-copy-code@2/dist/docsify-copy-code.min.js"></script>
  <script src="//cdn.jsdelivr.net/npm/docsify@4/lib/plugins/zoom-image.min.js"></script>
</body>
</html>
"""


def redirect_404(label: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta http-equiv="refresh" content="0; url=./#/">
  <title>页面跳转中…</title>
</head>
<body>
  <p>如果页面没有自动跳转，请<a href="./#/">点击进入 {label}</a>。</p>
</body>
</html>
"""


def sync_ai(repo_root: Path, check: bool) -> dict:
    dest = repo_root / "source" / "learn" / AI_COURSE
    stats = {"lessons": 0, "written": 0, "images": 0}
    # 预拉取全部课文，校验证据完整；同时收集正文引用的 zh-CN 图片文件名
    lessons: list[tuple[str, str, str]] = []
    lesson_images: dict[str, set[str]] = {}  # 每课引用的图片文件名
    for lesson, title in zip(AI_LESSONS, AI_TITLES):
        rel = f"{AI_TRANS_ROOT}/{lesson}/README.md"
        text = fetch_text(rel, repo=AI_REPO, raw=False)  # API contents 比 raw 稳定
        if not text.strip():
            raise RuntimeError(f"空课文：{rel}")
        imgs = {posixpath.basename(m.group(1))
                for m in re.finditer(r'translated_images/zh-CN/([^\s)]+)', text)}
        lesson_images[lesson] = imgs
        lessons.append((lesson, title, rewrite_ai_links(text, lesson)))
    stats["lessons"] = len(lessons)
    stats["images"] = sum(len(v) for v in lesson_images.values())
    # 从 tarball 提取图片字节（按文件名匹配 translated_images/zh-CN/）
    tb = load_tarball(AI_REPO)
    img_blobs: dict[str, bytes] = {}
    all_used = set().union(*lesson_images.values()) if lesson_images else set()
    for rel_path, blob in tb.items():
        if "/translated_images/zh-CN/" in rel_path or rel_path.startswith("translated_images/zh-CN/"):
            fname = posixpath.basename(rel_path)
            if fname in all_used:
                img_blobs[fname] = blob

    # 课程首页
    home = [
        "# AI Agents for Beginners · 中文版\n",
        "> 微软官方《AI Agents for Beginners》18 课中文版在线阅读。\n",
        "> 原仓库：[microsoft/ai-agents-for-beginners](https://github.com/microsoft/ai-agents-for-beginners) · MIT 许可。\n",
        "\n## 课程目录\n",
    ]
    for lesson, title, _ in lessons:
        home.append(f"- [{title}](docs/{lesson}/README.md)")
    home += [
        "\n## 关于\n",
        "本课件镜像自官方仓库中文翻译目录，正文配图一并本地镜像，可离线阅读。",
        "代码样本与练习请回到原仓库查看；本站仅做静态阅读镜像，版权归微软及原作者所有。\n",
    ]
    sidebar = ["- [课程首页](README.md)\n", "- <strong>18 课目录</strong>"]
    for lesson, title, _ in lessons:
        sidebar.append(f"  - [{title}](docs/{lesson}/README.md)")

    if check:
        print(f"[ai-agents] check: lessons={len(lessons)} images={len(img_blobs)} "
              f"home_chars={sum(len(x) for x in home)}")
        return stats

    for lesson, _, text in lessons:
        if atomic_write(dest / "docs" / lesson / "README.md", text):
            stats["written"] += 1
        for fname in lesson_images[lesson]:
            blob = img_blobs.get(fname)
            if blob is not None and atomic_write(dest / "docs" / lesson / fname, blob):
                stats["written"] += 1
    # 清理旧的 docs/assets/（改用同目录裸文件名后不再需要）
    old_assets = dest / "docs" / "assets"
    if old_assets.is_dir():
        for old in old_assets.iterdir():
            if old.is_file():
                old.unlink()
        old_assets.rmdir()
    for rel, content in [
        ("README.md", "\n".join(home)),
        ("_sidebar.md", "\n".join(sidebar) + "\n"),
        ("index.html", docsify_shell(
            "AI Agents for Beginners", f"https://github.com/{AI_REPO}",
            "微软官方 AI 智能体入门 18 课中文版：框架、设计模式、工具调用、RAG、多智能体、协议、记忆与安全。",
            "cybermap-ai-agents-theme", "搜索课程 / 智能体 / RAG / MCP")),
        ("404.html", redirect_404("AI Agents for Beginners 课程")),
        (".nojekyll", ""),
    ]:
        if atomic_write(dest / rel, content):
            stats["written"] += 1
    return stats


def sync_gp(repo_root: Path, check: bool) -> dict:
    dest = repo_root / "source" / "learn" / GP_COURSE
    stats = {"md": 0, "assets": 0, "written": 0}
    docs: dict[str, str] = {}
    for rel in GP_MD:
        docs[rel] = rewrite_gp_links(fetch_text(rel, repo=GP_REPO, raw=False))
    assets: dict[str, bytes] = {}
    for rel in GP_ASSETS:
        assets[posixpath.basename(rel)] = fetch_bytes(rel, repo=GP_REPO)
    stats["md"], stats["assets"] = len(docs), len(assets)

    if check:
        total = sum(len(v) for v in assets.values())
        print(f"[gp-training] check: md={len(docs)} assets={len(assets)} asset_bytes={total}")
        return stats

    for rel, text in docs.items():
        if atomic_write(dest / "docs" / rel, text):
            stats["written"] += 1
    for fname, raw in assets.items():
        if atomic_write(dest / "docs" / fname, raw):
            stats["written"] += 1
    # 清理旧的 docs/assets/（改用同目录裸文件名后不再需要）
    old_assets = dest / "docs" / "assets"
    if old_assets.is_dir():
        for old in old_assets.iterdir():
            if old.is_file():
                old.unlink()
        old_assets.rmdir()
    home = (
        "# GPTraining\n\n"
        "> 从 1+1 到下一个 Token：在 Mac (M3 Ultra) 上从零训练 GPT 的一次完整实验。\n\n"
        "这是本站原创课件，包含 180 万参数字符级 GPT 的真实训练记录，以及五套算术教材的对照实验——"
        "所有数字都有代码与日志对应。\n\n"
        "- [完整长文报告](docs/REPORT.md)\n"
        "- [仓库 README 速览](docs/README.md)\n\n"
        "> 五课交互式「训练舱」为动态应用，需运行后端，请到原仓库体验："
        "[ohalo/GPTraining](https://github.com/ohalo/GPTraining)。\n"
    )
    sidebar = (
        "- [课件首页](README.md)\n"
        "- <strong>正文</strong>\n"
        "  - [完整长文报告](docs/REPORT.md)\n"
        "  - [README 速览与 30 秒结论](docs/README.md)\n"
        "- <strong>延伸</strong>\n"
        "  - [原始仓库（含交互训练舱）](https://github.com/ohalo/GPTraining)\n"
    )
    for rel, content in [
        ("README.md", home),
        ("_sidebar.md", sidebar),
        ("index.html", docsify_shell(
            "GPTraining", f"https://github.com/{GP_REPO}",
            "从 1+1 到下一个 Token：在 Mac 上从零训练 GPT 的完整实验与五套算术教材对照，全部数据来自真实代码与日志。",
            "cybermap-gptraining-theme", "搜索实验 / 训练 / 算术 / Token")),
        ("404.html", redirect_404("GPTraining 课件")),
        (".nojekyll", ""),
    ]:
        if atomic_write(dest / rel, content):
            stats["written"] += 1
    return stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, default=REPO_DEFAULT)
    ap.add_argument("--check", action="store_true", help="只拉取校验，不写盘")
    ap.add_argument("--only", choices=["ai-agents", "gp-training"], help="只同步某一个课件")
    args = ap.parse_args()

    results: dict[str, dict] = {}
    try:
        if args.only in (None, "ai-agents"):
            results["ai-agents"] = sync_ai(args.repo, args.check)
        if args.only in (None, "gp-training"):
            results["gp-training"] = sync_gp(args.repo, args.check)
    except Exception as e:  # noqa: BLE001
        print(f"FAIL: {e}", file=sys.stderr)
        return 2

    print("ok: " + json.dumps(results, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
