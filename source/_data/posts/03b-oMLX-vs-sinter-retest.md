---
title: oMLX vs sinter 重测：快一倍的说法过期了
date: 2026-12-12
category: 引擎对比
tags: oMLX, sinter, DFlash2, MTP, 重测
summary: 重测：sinter 158 vs oMLX 135 tok/s，差距缩到 12–17%；长上下文 oMLX prefill 快、sinter decode 稳。
slug: 03b-oMLX-vs-sinter-retest
order: 3
---

> 实测环境：Mac Studio M3 Ultra / 60 核 GPU / 256GB 统一内存 / macOS 26 / Metal 4
> 测试日期：2026-12-12
> 引擎：sinter v0.31.1（DFlash2 + kv-int8） vs oMLX 0.8.5（MTP depth=1）
> 模型：Qwen4-35B-A3B

## 结论先行

**两天前我们说 sinter 比 oMLX 快近一倍。今天重测，只快 12–17%。**

不是 sinter 变慢了，是 oMLX 换上了更好的配置、sinter 也升了级——同一对引擎，结论就变了。这篇文章讲清楚三件事：

1. 纯生成速度：sinter 158 tok/s vs oMLX 135 tok/s，差距缩到 12–17%
2. 长上下文 prefill：oMLX 反而更快（97K 快 9%，196K 快 8%）
3. oMLX 有个隐藏坑：**默认开着 thinking，短回答全烧在思考上，正文几乎出不来**

## 一、「快一倍」的说法，过期了

先看两天前的旧账：

| 日期 | oMLX | sinter | 结论 |
|---|---:|---:|---|
| 12-10 旧测 | 115.6 tok/s | 180–215 tok/s | sinter 快近一倍 |
| 12-12 重测 | 135 tok/s | 158 tok/s | sinter 快 12–17% |

变化来自两边都在动：

- **oMLX**：把 `mtp_fixed_depth` 从默认 3 固定成 1，`qwen4_ple_ssd_offload` 关掉（256GB 内存够用，不用拿 13GB 空间换速度）。这套配置直接把 oMLX 从 115 拉到 135。
- **sinter**：升到 v0.31.1，修了长上下文的 QSA bug，生成速度这一档基本没变。

所以「快一倍」不是测错了，是**配置变了**。这也是为什么跑分文章要标注配置——脱离配置的 tok/s 数字没有意义。

## 二、同口径实测：纯生成速度

为了让数字可比，我们让两边写同一篇 400 词散文、temperature=0、上限 256 token。这是统计最稳的一档。

| 引擎 | 投机解码 | TTFT | 生成速度 | 有效正文 |
|---|---|---:|---:|---:|
| **sinter** | DFlash2 (block=8) | 318 ms | **158.1 tok/s** | 256 / 256 |
| oMLX | MTP (depth=1) | 160 ms | 135.2 tok/s | 2 / 256（其余是思考） |

**解读**：同为生成 256 个 token，sinter 158 vs oMLX 135，快约 17%。差距比旧测小得多——DFlash2 一次猜一整块（8 token）并行验证，MTP 一次猜一个，理论上限确实更高，但 oMLX 优化到位后没有拉开代差。

## 三、长上下文：oMLX prefill 快，sinter decode 稳

这是本次重测最反直觉的一块。相同填充文本、随机 nonce 绕开缓存、短输出。

| prompt tokens | 引擎 | TTFT（首字延迟） | decode 速度 |
|---:|---|---:|---:|
| 82K | sinter | 45.8 s | **74.7 tok/s** |
| 82K | **oMLX** | **41.3 s** | 73.7 tok/s |
| 166K | sinter | 93.4 s | **68.2 tok/s** |
| 166K | **oMLX** | **86.3 s** | 44.8 tok/s |

**解读**：

- **prefill（等首字）**：oMLX 在 97K / 196K 都比 sinter 快 5–9%。说明 oMLX 的 prefill kernel 优化更好，长文档灌进去出第一个字更快。
- **decode（逐字生成）**：97K 时两者几乎持平（74.7 vs 73.7），但到 196K 时 sinter 稳在 68.2，oMLX 掉到 44.8（掉速 39%）。**上下文越长，sinter 的 DFlash2 + QSA 越显稳**。

一句话概括：**oMLX 让你更快看到第一个字，sinter 让你后面的字吐得更稳**。

## 四、oMLX 的隐藏坑：thinking 吃掉了你的输出

这一条对实际使用影响最大，单独拎出来讲。

oMLX 默认 `enable_thinking=true`。这意味着你问一个简单问题，模型先在思考里写一大段，最后才吐出答案——而这段思考是算在输出 token 里的。

实测：

| 场景 | 总输出 token | 其中 reasoning | 正文 |
|---|---:|---:|---:|
| 问「2+2」 | 24 | 22 | 「4」 |
| 写 400 词散文 | 256 | 254 | 几乎没出来 |

写散文那次尤其夸张：256 个 token 里 254 个是思考，正文基本被挤没了，返回 `finish_reason=length`——看起来像「模型不会写」，其实是 token 预算全烧在思考上了。

**解法很简单**：请求里加 `enable_thinking: false`，实测 reasoning 从 22 直接归零，答案立刻干净。或者去 Dashboard 的模型设置里关掉。

sinter 这边的 DFlash2 路径在这些测试里 reasoning 始终是 0，输出全是有效正文——这是它不需要额外调的地方。

## 五、怎么选

| 你的情况 | 选谁 |
|---|---|
| 追求纯生成速度、长文本/ Agent 场景 | **sinter**（158 tok/s，196K 下 decode 稳） |
| 想要图形界面、开箱即用、长文档快速出首字 | **oMLX**（记得关 thinking） |
| 上下文 100K 以内、两者都行 | 看习惯，差距不大 |
| 内存紧张 | oMLX 开 PLE offload 省 13GB（代价是慢一点） |

**注意**：sinter v0.31.1 修好了之前 113K/227K 的长上下文退化；到 ~300K 仍是概率边界（同一深度两次一 MISS 一 HIT）。oMLX 本轮没跑 needle 检索，标称 1M 上下文的召回能力未验证。

## 结语

两天前说「快一倍」，今天变成「快 12%」——这不是谁测错了，而是引擎迭代太快，配置的影响比引擎本身的代差还大。

跑分文章的价值不在于那个数字，而在于标注清楚：什么版本、什么配置、什么口径。脱离这三点谈 tok/s，都是耍流氓。

---

*完整实测数据与配置模板见 cyberMap（https://cybermap.halo26812.eu.org/）。测试脚本与原始数据已开源在本地工作区，可复现。*
