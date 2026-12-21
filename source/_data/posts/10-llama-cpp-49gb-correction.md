---
title: llama.cpp 内存会涨到 49GB？先把数据的出处讲清楚
date: 2026-12-13
category: 勘误
tags: llama.cpp,内存,KV cache,勘误
summary: 49GB 不是 KV cache，出处是第三方实测，先把数据口径讲清楚。
slug: 10-llama-cpp-49gb-correction
order: 10
---
> **勘误说明**：本文早期版本标题为《llama.cpp 为什么被淘汰：内存涨到 49GB》，并标注「Mac Studio M3 Ultra 实测」。核查发现，llama.cpp 的 90–116 tok/s 与 49GB 并非本机实测，而是引自第三方在 **MacBook Pro M5 Max 128GB** 上、用 **Heretic 无审查版 Q6_K（51GB）** 跑出的公开数据；内存增长的真实原因也不是稿件写的「KV cache 预分配」，而是 **PLE 嵌入表的 mmap 页缓存无法限制**。本机从未跑过 llama.cpp。本文已按原始数据重做标注与结论。给读者添麻烦了。

> 数据来源：本机实测（Ollama / oMLX / sinter，Mac Studio M3 Ultra 60 核 GPU / 256GB）＋ 第三方公开实测（llama.cpp / Splash，MacBook Pro M5 Max 128GB）
> 核查日期：2026-12-13

## 结论先行

**llama.cpp 在这组对比里的问题不是"慢"，也不是"KV cache 失控"，而是缺一个能锁住内存上限的旋钮。**

- 第三方实测：llama.cpp 跑 Qwen4-35B 的 Heretic Q6_K，内存从 34.9GB 一路涨到 49.1GB，没有上限选项。
- 同一份数据里，Splash 用同样的模型把内存**锁在 40GB**，速度还跑到 193–213 tok/s。
- 所以准确的说法是：**这是具体实现的可控参数问题，不是 llama.cpp 的架构宿命，更不是 Mac 统一内存的硬伤。**

## 一、先把数据出处讲清楚

这是上一版最容易误导人的地方。两个来源必须分开：

| 来源 | 机器 | 模型 | 数据 |
|---|---|---|---|
| 本机实测 | Mac Studio M3 Ultra / 60 核 GPU / 256GB | Qwen4-35B-A3B 原版 4bit | Ollama 70、oMLX 105.8–115.6、sinter 180–215 tok/s；oMLX / sinter 常驻约 36GB |
| 第三方公开实测 | MacBook Pro M5 Max / 128GB | Qwen4-35B-A3B **Heretic Q6_K（51GB 文件）** | llama.cpp 约 90–116 tok/s、内存 34.9→49.1GB；Splash 193–213 tok/s、内存锁 40GB |

上一版把两组数据放进同一张表，直接对比「llama.cpp 49GB vs oMLX / sinter 36GB」。这是**机器、模型、量化、任务全不同**的对比，不成立。本机从没有跑过 llama.cpp——12-10 曾准备测试，但下载中断后用户改选了 oMLX，相关目录已不存在。

## 二、49GB 到底是怎么涨上去的

第三方原文写得很明确：

> 「llama.cpp 有一個缺點。大表用 mmap 懶讀，讀過的頁會留在記憶體，而且沒有上限選項。我的考試過程中，記憶體從 34.9GB 一路漲到 49.1GB。」

这里的"大表"是 Qwen4 的 **n-gram PLE 嵌入表**——约 20.5B 参数。Qwen4 主体 35B 每次只激活 3B，加上这张表，Q6_K 量化后文件有 51GB。这张表只是查表用，不需要整张常驻。

- **真实机制**：mmap 懒加载，读过的页留在内存，llama.cpp 没有上限参数。跑长会话（四道编程题）时页面不断被读到，内存就一路上涨。
- **不是 KV cache**：llama.cpp 的 KV cache 恰好相反——启动时按 `-c` 一次性预分配，不随对话增长，还能用 `-ctk/-ctv` 量化、用 `--cache-ram` 设上限。上一版把这两件事说反了。

## 三、关键对照：同模型下 Splash 能锁住内存

最有说服力的其实不是 llama.cpp 和 oMLX / sinter 比，而是**同一个第三方、同一个模型文件**下的引擎对比：

| 方案（同为 M5 Max 128GB + Heretic Q6_K） | 生成速度 | 内存 |
|---|---:|---|
| llama.cpp b12969 + MTP 头（猜 1 个） | 105–109 tok/s（编程题） | 34.9 → 49.1GB，无上限 |
| **Splash 1.7.6 + DFlash2** | **193–213 tok/s** | **33–36GB，上限锁 40GB** |

Splash 的做法是给内存装了旋钮：`--max-memory 40G` 设硬上限、`--ple-memory 2G` 限制 PLE 表常驻量、`--max-cache-disk 64G` 把溢出的对话缓存放 SSD。连续塞 10 段各 8.5–9.3 万 token 的长对话，内存涨到 40GB 就停住；最早那段对话再问一次，从 SSD 读回 1.1 秒，重新计算要 21.8 秒。

所以结论要收回来：**内存上涨不是 llama.cpp 的宿命，是它没有提供限制旋钮**。同一份 51GB 模型，换个引擎就能锁在 40GB。

## 四、那到底怎么选

上一版说「llama.cpp 被淘汰」，太绝对。它仍有明确的位置：

| 场景 | 建议 |
|---|---|
| 要用社区量化（如 Heretic 无审查版）、新模型第一时间能跑 | llama.cpp 仍是最快的适配路径，b12969 在 2026-12-03 就支持了 Qwen4；只是要盯住内存 |
| 要极致速度 + 可控内存上限（第三方同模型数据） | Splash：193–213 tok/s，内存锁 40GB |
| 要图形界面、开箱即用、Mac 原生 | oMLX（本机 115.6 tok/s，36GB；记得 `mtp_fixed_depth=1`、关 thinking） |
| 要极致速度、长文本 / Agent | sinter（本机 180–215 tok/s，DFlash2 + kv-int8，常驻约 36GB） |
| 只想快速跑起来 | Ollama（本机 70 tok/s，零配置） |

上一版提的三条 llama.cpp 适用场景（GGUF 生态独占模型、内存 128GB+、跨平台编译）仍然成立，但要补上最重要的一条：**它是开源免费的，且社区量化生态最全**——这也是第三方那篇实测选 Heretic 版时能跑起来的原因。

## 五、一句更正

上一版说「llama.cpp 输在速度不差但内存失控，在 Mac 上是硬伤」。准确说法应该是：

**llama.cpp 缺的是内存上限旋钮；同一份模型在 Splash 上能锁 40GB、还快一倍。这是引擎实现差异，不是 Mac 统一内存架构的硬伤，也不足以判定一个引擎"被淘汰"。**

本机实测部分（Ollama / oMLX / sinter）不受影响；llama.cpp 相关数字与机制均已按第三方原始文章更正。

---

*完整实测记录与勘误清单见 cyberMap（https://cybermap.halo26812.eu.org/）。第三方数据来源：lifecheatslab《Qwen 4 無審查模型 Mac 實測》（2026-12-04）。*
