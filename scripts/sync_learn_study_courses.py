#!/usr/bin/env python3
"""把 2026-12-23 收录的「提示词与教程」两条同步为 /learn/ 下的 docsify 课件：

1. rohitg00/ai-engineering-from-scratch：i18n/zh/README.md 中文总览 + phases/ 下 542 课英文原文；
2. shanraisshan/claude-code-best-practice：README + best-practice/implementation/
   orchestration-workflow/tutorial/tips/reports/videos 等 53 篇核心文档。

设计（与 sync_learn_new_courses.py 同构）：
- 全程标准库，codeload tarball 一次下载（本地缓存复用），原子写入、可重复执行（内容相同跳过）；
- docsify 坑规避：正文图片一律落地到「引用它的 md 同目录」+ 裸文件名引用；
  镜像内 md 链接一律重写为课件根路径 docs/...；仓库外文件转 GitHub blob/tree 外链；
- 不镜像代码样本、changelog、交互应用与视频文件（外链回原仓库）。
- index.html（docsify 壳）由本脚本生成；_sidebar.md / README.md / 404.html / .nojekyll 一并生成。

用法：
    python scripts/sync_learn_study_courses.py --check
    python scripts/sync_learn_study_courses.py --only ai-engineering
    python scripts/sync_learn_study_courses.py
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import posixpath
import re
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

REPO_DEFAULT = Path(__file__).resolve().parents[1]
CACHE = Path("/tmp/cybermap-learn-tarballs")

AE_COURSE = "ai-engineering-from-scratch"
AE_REPO = "rohitg00/ai-engineering-from-scratch"
CC_COURSE = "claude-code-best-practice"
CC_REPO = "shanraisshan/claude-code-best-practice"

UA = {"User-Agent": "cybermap-daily/1.0"}
LINK_RE = re.compile(r"(\[[^\]]*\]\()([^)]+)(\))")
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".bmp", ".avif")
HTML_ATTR_RE = re.compile(r'(<(?:img|source|a)\b[^>]*?\b(src|srcset|href)=")([^"]+)(")', re.I)

# 课程中文标题（从上游 i18n/zh/README.md 表格提取，人工核对，不臆造）
CC_GROUPS = [
    ("核心概念 · Best Practice", ["best-practice/"]),
    ("落地实现 · Implementation", ["implementation/"]),
    ("编排工作流 · Orchestration", ["orchestration-workflow/"]),
    ("入门教程 · Tutorial", ["tutorial/"]),
    ("开发工作流 · Development Workflows", ["development-workflows/"]),
    ("实战技巧 · Tips", ["tips/"]),
    ("深度报告 · Reports", ["reports/"]),
    ("访谈与视频文字稿 · Videos", ["videos/"]),
]

_TARBALLS: dict[str, dict[str, bytes]] = {}


def load_tarball(repo: str) -> dict[str, bytes]:
    """下载仓库 main 分支 tarball（本地磁盘缓存），返回 {相对路径: 字节}。"""
    if repo in _TARBALLS:
        return _TARBALLS[repo]
    CACHE.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE / (repo.replace("/", "__") + ".tar.gz")
    if not cache_file.is_file() or cache_file.stat().st_size < 1000:
        url = f"https://codeload.github.com/{repo}/tar.gz/refs/heads/main"
        last = None
        for i in range(3):
            try:
                req = urllib.request.Request(url, headers=UA)
                with urllib.request.urlopen(req, timeout=180) as resp:
                    blob = resp.read()
                tmp = cache_file.with_suffix(".tmp")
                tmp.write_bytes(blob)
                os.replace(tmp, cache_file)
                break
            except Exception as e:  # noqa: BLE001
                last = e
                if i < 2:
                    time.sleep(2)
        else:
            raise RuntimeError(f"tarball 下载失败 {repo}: {last}")
    files: dict[str, bytes] = {}
    with tarfile.open(cache_file, "r:gz") as tf:
        for member in tf.getmembers():
            if member.isfile():
                rel = member.name.split("/", 1)[-1] if "/" in member.name else member.name
                f = tf.extractfile(member)
                if f:
                    files[rel] = f.read()
    _TARBALLS[repo] = files
    return files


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


def is_image(path: str) -> bool:
    return posixpath.splitext(path)[1].lower() in IMG_EXT


class Mirror:
    """把上游相对路径映射到镜像路径，并重写正文链接与图片。"""

    def __init__(self, repo: str, files: dict[str, bytes], doc_map: dict[str, str],
                 dest: Path, stats: dict):
        self.repo = repo
        self.files = files
        self.doc_map = doc_map
        self.dest = dest
        self.stats = stats
        self.written_paths: dict[Path, bytes] = {}

    def _write(self, dest_path: Path, raw: bytes) -> str:
        """落地文件（内容去重 + 同目录同名冲突加短哈希），返回相对该目录的裸文件名。"""
        cur = self.written_paths.get(dest_path)
        if cur is not None and cur != raw:
            p = dest_path
            stem, ext = posixpath.splitext(p.name)
            digest = hashlib.sha1(raw).hexdigest()[:6]
            dest_path = p.with_name(f"{stem}-{digest}{ext}")
        self.written_paths[dest_path] = raw
        return dest_path.name

    def rewrite(self, text: str, upstream_rel: str, dest_rel: str) -> str:
        """重写 markdown 链接 + HTML src/srcset/href。"""
        base_dir = posixpath.dirname(upstream_rel)
        dest_dir = posixpath.dirname(dest_rel) if dest_rel != "README.md" else ""
        dest_root = self.dest / "docs" / dest_dir

        def target_of(href: str) -> str:
            path, hash_mark, anchor = href.partition("#")
            if path.startswith(("http://", "https://", "//", "mailto:", "data:", "#")):
                return href
            resolved = posixpath.normpath(posixpath.join(base_dir, path)) if path else base_dir
            suffix = ("#" + anchor) if hash_mark else ""
            if is_image(resolved):
                blob = self.files.get(resolved)
                if blob is None:
                    self.stats["missing_images"] += 1
                    return f"https://raw.githubusercontent.com/{self.repo}/main/{resolved}{suffix}"
                fname = self._write(dest_root / posixpath.basename(resolved), blob)
                self.stats["images"] += 1
                return fname + suffix
            mapped = self._map_doc(resolved)
            if mapped is not None:
                return "docs/" + mapped + suffix
            self.stats["external_links"] += 1
            kind = "tree" if (resolved in self._dirs() or not posixpath.splitext(resolved)[1]) else "blob"
            return f"https://github.com/{self.repo}/{kind}/main/{resolved}{suffix}"

        def repl_md(m: re.Match) -> str:
            return m.group(1) + target_of(m.group(2).strip()) + m.group(3)

        def repl_html(m: re.Match) -> str:
            attr = m.group(2).lower()
            val = m.group(3).strip()
            cand = val.split(",", 1)[0].strip().split(" ", 1)[0]
            new = target_of(cand)
            if attr == "srcset" and "," in val:
                new = new + val[len(cand):]
            return m.group(1) + new + m.group(4)

        return HTML_ATTR_RE.sub(repl_html, LINK_RE.sub(repl_md, text))

    def _dirs(self) -> set[str]:
        if not hasattr(self, "_dir_cache"):
            ds = set()
            for k in self.files:
                parts = k.split("/")
                for i in range(1, len(parts)):
                    ds.add("/".join(parts[:i]))
            self._dir_cache = ds
        return self._dir_cache

    def _map_doc(self, resolved: str) -> str | None:
        if resolved in self.doc_map:
            return self.doc_map[resolved]
        for candidate in (resolved + "/README.md", resolved + "/docs/en.md"):
            if candidate in self.doc_map:
                return self.doc_map[candidate]
        return None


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


def commit_written(mirror: Mirror, stats: dict) -> None:
    for path, raw in mirror.written_paths.items():
        if atomic_write(path, raw):
            stats["written"] += 1


def sync_ai_engineering(repo_root: Path, check: bool) -> dict:
    dest = repo_root / "source" / "learn" / AE_COURSE
    files = load_tarball(AE_REPO)
    stats = {"lessons": 0, "images": 0, "external_links": 0, "missing_images": 0,
             "written": 0, "chapters": 0}
    en_docs = sorted(k for k in files if k.startswith("phases/") and k.endswith("/docs/en.md"))
    zh_readme = "i18n/zh/README.md"
    if zh_readme not in files:
        raise RuntimeError("缺少中文总览 i18n/zh/README.md")

    # 上游路径 -> 镜像 docs/ 下相对路径
    doc_map: dict[str, str] = {}
    for up in en_docs:
        # phases/<phase>/<lesson>/docs/en.md -> <phase>/<lesson>/README.md
        rel = "/".join(up.split("/")[1:-2]) + "/README.md"
        doc_map[up] = rel
    doc_map[zh_readme] = "zh-overview/README.md"

    # 从中文总览提取 20 阶段中文名 + 542 课中文标题（按出现顺序）
    zh_text = files[zh_readme].decode("utf-8", "replace")
    chapters: list[dict] = []
    cur_chapter = None
    phase_re = re.compile(r"(?:###\s+阶段\s*(\d+)：|<summary><b>阶段\s*(\d+)\s*[—-])\s*([^`<]+)")
    lesson_re = re.compile(r"\|\s*\d+\s*\|\s*\[([^\]]+)\]\(([^)]+)\)\s*\|")
    for line in zh_text.splitlines():
        pm = phase_re.search(line)
        if pm:
            num = pm.group(1) or pm.group(2)
            title = pm.group(3).strip()
            cur_chapter = {"num": int(num), "title": f"阶段 {num}：{title}", "lessons": []}
            chapters.append(cur_chapter)
            continue
        lm = lesson_re.search(line)
        if lm and cur_chapter is not None:
            title, href = lm.group(1).strip(), lm.group(2).strip()
            up = posixpath.normpath(posixpath.join(posixpath.dirname(zh_readme), href))
            if up not in doc_map and up + "/docs/en.md" in doc_map:
                up = up + "/docs/en.md"
            if up in doc_map:
                cur_chapter["lessons"].append((title, doc_map[up]))

    mapped_lessons = sum(len(c["lessons"]) for c in chapters)
    if mapped_lessons != len(en_docs):
        raise RuntimeError(f"中文目录课程数 {mapped_lessons} 与英文原文 {len(en_docs)} 不一致")
    stats["lessons"] = len(en_docs)
    stats["chapters"] = len(chapters)

    mirror = Mirror(AE_REPO, files, doc_map, dest, stats)
    texts: dict[str, str] = {}
    for up, rel in doc_map.items():
        texts[rel] = mirror.rewrite(files[up].decode("utf-8", "replace"), up, rel)

    home = [
        "# AI Engineering from Scratch · 中文导览\n",
        "> 实现模型内部机制、检索流水线与智能体运行时：542 课、20 阶段，Python / TypeScript / Rust / Julia / Go。\n",
        "> 本课件镜像自 [rohitg00/ai-engineering-from-scratch](https://github.com/rohitg00/ai-engineering-from-scratch)（MIT 许可）：",
        "中文总览与课程目录来自上游 `i18n/zh/README.md`，542 篇课文为上游英文原文 `phases/*/docs/en.md`；",
        "完整代码示例、练习与交互式实验请回到原仓库或官网查看。\n",
        "- [中文完整课程目录（20 阶段 / 542 课）](docs/zh-overview/README.md)\n",
        "\n## 20 阶段速览\n",
    ]
    for ch in chapters:
        first = ch["lessons"][0][1]
        home.append(f"- [{ch['title']}](docs/{first}) · {len(ch['lessons'])} 课")
    home.append("\n> 本站仅做静态阅读镜像，版权归原作者所有。\n")

    sidebar = ["- [课件首页](README.md)\n", "- [中文完整课程目录](docs/zh-overview/README.md)"]
    for ch in chapters:
        sidebar.append(f"- <strong>{ch['title']}（{len(ch['lessons'])} 课）</strong>")
        for title, rel in ch["lessons"]:
            sidebar.append(f"  - [{title}](docs/{rel})")

    if check:
        print(f"[ai-engineering] check: chapters={len(chapters)} lessons={len(en_docs)} "
              f"images={stats['images']} external={stats['external_links']} "
              f"missing_images={stats['missing_images']} home_chars={sum(len(x) for x in home)}")
        return stats

    for rel, text in texts.items():
        if atomic_write(dest / "docs" / rel, text):
            stats["written"] += 1
    commit_written(mirror, stats)
    for rel, content in [
        ("README.md", "\n".join(home)),
        ("_sidebar.md", "\n".join(sidebar) + "\n"),
        ("index.html", docsify_shell(
            "AI Engineering from Scratch", f"https://github.com/{AE_REPO}",
            "从零开始的 AI 工程：20 阶段 542 课，实现模型内部机制、检索流水线与智能体运行时，中文目录配英文原文。",
            "cybermap-ae-from-scratch-theme", "搜索阶段 / 课程 / RAG / Agent")),
        ("404.html", redirect_404("AI Engineering from Scratch 课件")),
        (".nojekyll", ""),
    ]:
        if atomic_write(dest / rel, content):
            stats["written"] += 1
    return stats


def cc_core_docs(files: dict[str, bytes]) -> list[str]:
    prefixes = ("best-practice/", "implementation/", "orchestration-workflow/",
                "tutorial/", "tips/", "reports/", "videos/",
                "development-workflows/rpi/rpi-workflow.md",
                "development-workflows/cross-model-workflow/")
    out = ["README.md"]
    for k in sorted(files):
        if not k.lower().endswith(".md"):
            continue
        if any(k.startswith(p) for p in prefixes):
            out.append(k)
    return out


def sync_claude_code(repo_root: Path, check: bool) -> dict:
    dest = repo_root / "source" / "learn" / CC_COURSE
    files = load_tarball(CC_REPO)
    stats = {"md": 0, "images": 0, "external_links": 0, "missing_images": 0, "written": 0}
    core = cc_core_docs(files)
    doc_map = {up: up for up in core}
    stats["md"] = len(core)
    mirror = Mirror(CC_REPO, files, doc_map, dest, stats)
    texts = {up: mirror.rewrite(files[up].decode("utf-8", "replace"), up, up) for up in core}

    sidebar = ["- [课件首页](README.md)\n", "- [原仓库总览 README](docs/README.md)"]
    for label, prefixes in CC_GROUPS:
        items = [up for up in core if up != "README.md" and any(up.startswith(p) for p in prefixes)]
        if not items:
            continue
        sidebar.append(f"- <strong>{label}</strong>")
        for up in items:
            name = posixpath.basename(up)[:-3]
            sidebar.append(f"  - [{name}](docs/{up})")

    home = [
        "# Claude Code 最佳实践\n",
        "> 从 vibe coding 到 agentic engineering：持续更新的 Claude Code 实践知识库镜像。\n",
        "> 来源：[shanraisshan/claude-code-best-practice](https://github.com/shanraisshan/claude-code-best-practice)。",
        "本课件收录 53 篇核心文档（含原仓库总览 README，覆盖概念、落地实现、编排工作流、入门教程、开发工作流、技巧、报告与访谈文字稿），",
        "按 docsify 在线阅读；变更日志、技能配置源码与视频素材请回到原仓库查看。\n",
        "- [原仓库总览 README](docs/README.md)\n",
        "\n## 内容导航\n",
    ]
    for label, prefixes in CC_GROUPS:
        items = [up for up in core if up != "README.md" and any(up.startswith(p) for p in prefixes)]
        home.append(f"### {label}\n")
        for up in items:
            home.append(f"- [{posixpath.basename(up)[:-3]}](docs/{up})")
        home.append("")
    home.append("> 本站仅做静态阅读镜像，版权归原作者所有。\n")

    if check:
        print(f"[claude-code] check: md={len(core)} images={stats['images']} "
              f"external={stats['external_links']} missing_images={stats['missing_images']} "
              f"home_chars={sum(len(x) for x in home)}")
        return stats

    for up, text in texts.items():
        if atomic_write(dest / "docs" / up, text):
            stats["written"] += 1
    commit_written(mirror, stats)
    for rel, content in [
        ("README.md", "\n".join(home)),
        ("_sidebar.md", "\n".join(sidebar) + "\n"),
        ("index.html", docsify_shell(
            "Claude Code 最佳实践", f"https://github.com/{CC_REPO}",
            "Claude Code 最佳实践知识库：Agents、Commands、Skills、MCP、记忆与编排工作流，从入门到工程化落地。",
            "cybermap-claude-code-theme", "搜索 Claude / Skills / Agents / MCP")),
        ("404.html", redirect_404("Claude Code 最佳实践课件")),
        (".nojekyll", ""),
    ]:
        if atomic_write(dest / rel, content):
            stats["written"] += 1
    return stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, default=REPO_DEFAULT)
    ap.add_argument("--check", action="store_true", help="只拉取校验，不写盘")
    ap.add_argument("--only", choices=["ai-engineering", "claude-code"], help="只同步某一个课件")
    args = ap.parse_args()

    results: dict[str, dict] = {}
    try:
        if args.only in (None, "ai-engineering"):
            results["ai-engineering"] = sync_ai_engineering(args.repo, args.check)
        if args.only in (None, "claude-code"):
            results["claude-code"] = sync_claude_code(args.repo, args.check)
    except Exception as e:  # noqa: BLE001
        print(f"FAIL: {e}", file=sys.stderr)
        return 2
    print("ok: " + json.dumps(results, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
