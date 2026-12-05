#!/usr/bin/env python3
"""把 youngyangyang04/llm-master 同步为 /learn/llm-master/ 下的 docsify 课件。

用法：
    python scripts/sync_learn_llm_master.py --source /path/to/llm-master
    python scripts/sync_learn_llm_master.py --check      # 只校验，不写盘

设计：
- 文档/图片从上游仓库复制到 source/learn/llm-master/，保持 docs/ 目录结构；
- **docs/ 下 md 的相对链接会被重写为从课件根出发的路径（docs/...）**：docsify 按站点根
  解析正文相对链接，而上游链接是相对 docs/ 写的，不重写会全部 404（2026-12-05 修复）；
- _sidebar.md 由上游 docs/README.md 的分组自动生成，避免手工罗列 200+ 条目；
- 学习中心首页 source/learn/index.html 做幂等登记（卡片/统计/知识地图）；
- 全程标准库、原子写入、可重复执行；index.html（docsify 壳）为独立模板，不由本脚本覆盖。
"""

from __future__ import annotations

import argparse
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path

REPO_DEFAULT = Path(__file__).resolve().parents[1]
COURSE_REL = Path("source/learn/llm-master")
HUB_REL = Path("source/learn/index.html")
SOURCE_URL = "https://github.com/youngyangyang04/llm-master"
SOURCE_REPO = "youngyangyang04/llm-master"

HUB_CARD = """      <article class="card">
        <span class="badge">中文 · 全栈路线</span>
        <h3>LLM Master</h3>
        <p>程序员的大模型全栈学习路线：从模型 API、Prompt 与 RAG，到 Agent、微调部署、Transformer 原理与大厂面试，200+ 篇中文教程按知识依赖逐级展开。</p>
        <div class="chips"><span>214 篇</span><span>学习路线</span><span>RAG</span><span>Agent</span><span>Transformer</span><span>面试</span></div>
        <a class="enter" href="/learn/llm-master/#/">开始阅读 →</a>
        <a class="src" href="https://github.com/youngyangyang04/llm-master" target="_blank" rel="noopener">源码：youngyangyang04/llm-master</a>
      </article>

"""

HUB_TOPIC = """      <div class="topic"><h4>10 · 全栈路线</h4><p>LLM Master：从模型 API 到 RAG、Agent、微调部署与面试的完整学习路线，200+ 篇中文教程逐级展开。</p></div>
"""

SIDEBAR_HEAD = """- [LLM Master 首页](README.md)
- [全部资料索引](docs/README.md)

- <strong>学习路线</strong>
  - [完整学习路线](docs/roadmap/README.md)
  - [大模型学习路线原文](docs/llm/README.md)
  - [阶段 0 · 开发者入门](docs/roadmap/beginner.md)
  - [阶段 1 · 应用开发](docs/roadmap/application.md)
  - [阶段 3 · Agent 路线](docs/roadmap/agent.md)
  - [阶段 5 · 面试路线](docs/roadmap/interview.md)

- <strong>专题索引</strong>
  - [RAG](docs/topics/rag.md)
  - [Agent](docs/topics/agent.md)
  - [微调](docs/topics/finetuning.md)
  - [部署与性能](docs/topics/deployment.md)
  - [Transformer](docs/topics/transformer.md)
  - [AI 编程](docs/topics/ai-coding.md)
"""

RE_404 = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta http-equiv="refresh" content="0; url=./#/">
  <title>页面跳转中…</title>
</head>
<body>
  <p>如果页面没有自动跳转，请<a href="./#/">点击进入 LLM Master 教程</a>。</p>
</body>
</html>
"""


def atomic_write(path: Path, text: str) -> bool:
    """内容相同则跳过，返回是否写入。"""
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return True


LINK_RE = re.compile(r"(\[[^\]]*\]\()([^)]+)(\))")


def rewrite_links(text: str, src_rel_in_docs: str) -> str:
    """把 docs/ 下某篇 md 的相对链接重写为从课件根出发的路径。

    docsify 按站点根解析正文相对链接；上游链接是相对 docs/ 写的，必须补 docs/ 前缀。
    例：docs/roadmap/README.md 里的 `[RAG](topics/rag.md)` → `docs/topics/rag.md`。
    外链、锚点、mailto 等原样保留；保留 #anchor 与 ?query。
    """
    cur_dir = posixpath.dirname(src_rel_in_docs)

    def repl(m: re.Match) -> str:
        href = m.group(2).strip()
        if href.startswith(("http://", "https://", "#", "mailto:", "data:", "//")):
            return m.group(0)
        # 拆出锚点与 query，只对路径部分做重写
        path, hash_mark, anchor = href.partition("#")
        path, query_mark, query = path.partition("?")
        if not path:
            return m.group(0)
        if path.startswith("/"):
            # 上游少数以 / 开头的链接（如 /ai/claude/recharge.md）本就相对 docs 根，
            # 直接以 docs 为基准，不再拼当前目录
            target = posixpath.normpath(path.lstrip("/"))
        else:
            target = posixpath.normpath(posixpath.join(cur_dir, path))
        new_href = "docs/" + target
        if query_mark:
            new_href += "?" + query
        if hash_mark:
            new_href += "#" + anchor
        return m.group(1) + new_href + m.group(3)

    return LINK_RE.sub(repl, text)


def build_sidebar(docs_dir: Path) -> str:
    """从 docs/README.md 的 ## 分组与 - [title](path) 列表生成 sidebar。"""
    source = (docs_dir / "README.md").read_text(encoding="utf-8")
    lines = SIDEBAR_HEAD.rstrip("\n").split("\n")
    link_re = re.compile(r"^-\s+\[([^\]]+)\]\(([^)]+)\)\s*$")
    in_section = False
    for raw in source.splitlines():
        if raw.startswith("## "):
            in_section = True
            lines += ["", f"- <strong>{raw[3:].strip()}</strong>"]
            continue
        if not in_section:  # 首个 ## 之前的条目已在 SIDEBAR_HEAD 中登记
            continue
        m = link_re.match(raw)
        if not m:
            continue
        title, href = m.group(1), m.group(2)
        if href.startswith(("http://", "https://")):
            lines.append(f"  - [{title}]({href})")
        else:
            lines.append(f"  - [{title}](docs/{href})")
    return "\n".join(lines) + "\n"


def git_show_head(repo: Path, rel: str) -> str:
    p = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{rel}"],
                       capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"git show HEAD:{rel} 失败：{p.stderr.strip()[:200]}")
    return p.stdout


def update_hub(repo: Path, stats: dict) -> tuple[str, list[str]]:
    """幂等地在学习中心首页登记课程：卡片 / 统计 / 知识地图 / meta。"""
    hub_path = repo / HUB_REL
    # 以工作区文件为基准（它就是 commit 实际读取的版本），文件缺失才回退到 HEAD
    original = (hub_path.read_text(encoding="utf-8") if hub_path.exists()
                else git_show_head(repo, HUB_REL.as_posix()))
    text = original
    changes: list[str] = []

    registered = "llm-master" in original

    if not registered:
        anchor = '    <div class="grid">\n'
        if anchor not in text:
            raise RuntimeError("学习中心首页未找到课程网格锚点")
        text = text.replace(anchor, anchor + HUB_CARD, 1)
        changes.append("课程卡片")
    if not registered and 'href="/learn/llm-master/' not in text:
        raise RuntimeError("卡片已写入但未找到 /learn/llm-master/ 入口")

    # 统计：课件数 +1，文档数按实际 md 数量累加（仅首次登记时）
    if not registered:
        count_m = re.search(r"<b>(\d+)</b><span>套在线课件</span>", text)
        docs_m = re.search(r"<b>(\d+)</b><span>篇文档内容</span>", text)
        if count_m and docs_m:
            new_count, new_docs = int(count_m.group(1)) + 1, int(docs_m.group(1)) + stats["md"]
            text = text.replace(count_m.group(0),
                                f"<b>{new_count}</b><span>套在线课件</span>", 1)
            text = text.replace(docs_m.group(0),
                                f"<b>{new_docs}</b><span>篇文档内容</span>", 1)
            changes += ["课件数", "文档数"]

    if "10 · 全栈路线" not in text:
        anchor = '    </div>\n  </section>\n\n  <section class="sec">\n    <h2>知识地图</h2>'
        # 定位 topics 网格的闭合标签：最后一个 topic 之后
        topic_anchor = '<p>AI System Design 中英文版对照阅读，校准术语并强化英文技术资料阅读能力。</p></div>'
        if topic_anchor in text:
            text = text.replace(topic_anchor, topic_anchor + "\n" + HUB_TOPIC.rstrip("\n"), 1)
            changes.append("知识地图")
        elif anchor in text:
            text = text.replace(anchor, HUB_TOPIC + anchor, 1)
            changes.append("知识地图")
    text = text.replace("七门课件按主题互相补足", "八门课件按主题互相补足")
    text = text.replace(
        "在线阅读 Hello-Agents、AI System Design 中英文版、Happy-LLM、LLM Universe、All-in-RAG 与 Claude Code 指南，覆盖大模型、RAG、智能体、推理系统与面试框架。",
        "在线阅读 Hello-Agents、AI System Design 中英文版、Happy-LLM、LLM Universe、All-in-RAG、Claude Code 指南与 LLM Master，覆盖大模型、RAG、智能体、推理系统与面试框架。",
    )
    text = text.replace(
        'AI 学习,AI 教程,AI 课件,Hello Agents,AI System Design,大模型,智能体,RAG,cyberMap',
        'AI 学习,AI 教程,AI 课件,Hello Agents,AI System Design,LLM Master,大模型,智能体,RAG,cyberMap',
    )
    return text, changes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, default=REPO_DEFAULT)
    ap.add_argument("--source", type=Path, help="上游 llm-master 仓库的本地路径")
    ap.add_argument("--check", action="store_true", help="只校验，不写盘")
    args = ap.parse_args()
    repo, dest = args.repo.resolve(), (args.repo / COURSE_REL).resolve()

    if not args.check:
        if not args.source or not (args.source / "docs" / "README.md").is_file():
            print("错误：--source 需指向含 docs/README.md 的 llm-master 仓库", file=sys.stderr)
            return 2

    md_files: list[Path] = []
    written: list[str] = []
    if args.source:
        src = args.source.resolve()
        for p in sorted(src.rglob("*.md")):
            rel = p.relative_to(src)
            if ".git" in rel.parts:
                continue
            md_files.append(rel)
        assets = [p.relative_to(src) for p in sorted((src / "docs" / "assets").rglob("*"))
                  if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".svg")]
    else:
        assets = []

    hub_text, hub_changes = update_hub(repo, {"md": len(md_files)}) if args.check else update_hub(repo, {"md": len(md_files)})

    if args.check:
        print(f"check: md={len(md_files)} assets={len(assets)} hub_changes={hub_changes}")
        print(f"course_dir={dest} exists={dest.is_dir()}")
        return 0 if dest.is_dir() else 1

    # 复制 md 与图片；docs/ 下的 md 需重写相对链接（docsify 按站点根解析）
    for rel in md_files + assets:
        target = dest / rel
        raw = (args.source / rel).read_bytes()
        if rel.suffix.lower() == ".md" and rel.parts[0] == "docs":
            text = raw.decode("utf-8")
            new_text = rewrite_links(text, rel.relative_to("docs").as_posix())
            raw = new_text.encode("utf-8")
        if target.exists() and target.read_bytes() == raw:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".tmp")
        tmp.write_bytes(raw)
        os.replace(tmp, target)
        written.append(rel.as_posix())

    if atomic_write(dest / "_sidebar.md", build_sidebar(args.source / "docs")):
        written.append("_sidebar.md")
    if atomic_write(dest / "404.html", RE_404):
        written.append("404.html")
    if atomic_write(dest / ".nojekyll", ""):
        written.append(".nojekyll")
    if atomic_write(repo / HUB_REL, hub_text):
        written.append(HUB_REL.as_posix())

    print(f"ok: md={len(md_files)} assets={len(assets)} written={len(written)} hub={hub_changes}")
    if written:
        print("changed:", ", ".join(written[:12]) + (" …" if len(written) > 12 else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
