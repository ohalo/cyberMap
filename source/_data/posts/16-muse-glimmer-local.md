---
title: Mac Studio 本地跑 Muse Glimmer 1.5：30B 多模态模型实测
date: 2026-12-21
category: 本地部署
tags: Muse Glimmer,多模态,DFlash2,Mac Studio,INT4
summary: 30B 多模态模型实测 48 tok/s，67K 长上下文全命中，图片理解过关。
slug: 16-muse-glimmer-local
order: 16
---
Meta 在 2026 年 12 月放出了 Muse Glimmer 1.5。29.6B 参数、原生支持图片和视频、上下文标称 1M+、Apache 2.0 协议——这几个关键词放在一起，对本地部署的人吸引力很大。

我在一台 Mac Studio M3 Ultra（256GB 统一内存）上把它装起来跑了一遍。结论先说：**INT4 量化版在 oMLX 下能稳定跑到 48 tok/s，长上下文到 67K token 的 needle 测试全部命中，图片理解也过关**。但安装过程中有几个"多出来的东西"和一篇没写清楚的坑，值得单独讲。

## 一、这台机器装了什么

先看最终落地文件，加起来约 23GB：

| 组件 | 大小 | 角色 |
| --- | --- | --- |
| Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf | 15 GB | 主模型，实际推理的就是它 |
| mmproj-Muse-Glimmer-1.5-30B-INT4.gguf | 1.5 GB | 视觉编码器，让模型能"看图" |
| Muse-Glimmer-1.5-30B-assistant | 5.1 GB | DFlash2 草稿模型，投机解码加速用 |
| Muse-Glimmer-1.5-30B-tokenizer | 27 MB | 分词器与聊天模板，没有权重 |

第一眼看到 assistant、tokenizer 也各自占一个"模型条目"，很容易以为装重复了。其实不是——**真正对话时只有一个主模型在服务**，其余三个是配套件：

- tokenizer 只有词表和 `chat_template.jinja`，负责把文字切成 token、决定对话格式；
- assistant 是个 5 层的草稿网络，先快速"猜"出后面几个 token，再交给主模型一次性验证，猜对就省掉逐字计算；
- mmproj 是视觉投影层，纯文本对话时根本不会加载。

统计文件也印证了这一点：161 次请求全部记在主模型名下，其余三个没有独立调用记录。

## 二、DFlash2：一个必须存在的"配角"

这里有个容易踩的坑。Muse Glimmer 1.5 走 Splash 引擎时，**草稿模型不是可选项，是启动硬依赖**。少一个符合要求的草稿，请求直接返回 409：

```
Splash needs the Muse-Glimmer-1.5-30B DFlash2 draft
(meta-models/Muse-Glimmer-1.5-30B-assistant) in a model directory
```

我一开始还下了另一个 GGUF 格式的草稿模型 `Muse-Glimmer-1.5-GGUF-dflash-int4`（1.7GB），结果它永远激活不了。查了引擎源码才明白：挑选草稿时只读候选目录下的 `config.json`，要求四个字段全对——`architectures` 含 DFlash2DraftModel、`hidden_size` 6656、`vocab_size` 202048、`num_target_layers` 52。oMLX 为那个 GGUF 生成的配置里偏偏缺了前两个关键字段，四项挂两项，直接被跳过。

所以最终保留的是官方的 BF16 草稿模型目录。那个 1.7GB 的 GGUF 版已经清掉——它和 assistant 是同一个草稿的不同格式拷贝，但在这套引擎下就是死重。

一句话：**装 Muse Glimmer 1.5，别只下主模型 GGUF，官方的 assistant 草稿目录必须一起下，否则启动就报错。**

## 三、实测：速度与长上下文

测试口径说明：速度用服务端 `usage.completion_tokens` 字段，而不是数流式 chunk——投机解码一次 emit 多个 token，chunk 数不等于 token 数，这是很多人测速测错的原因。所有请求关闭 thinking（`enable_thinking: false`），避免推理 token 干扰输出统计。

### 3.1 生成速度

连续三次 512 token 中文长文本生成：

| 次数 | 生成 token | 耗时 | 速度 |
| --- | --- | --- | --- |
| 1 | 512 | 10.69s | 47.9 tok/s |
| 2 | 512 | 10.52s | 48.66 tok/s |
| 3 | 512 | 10.59s | 48.35 tok/s |

均值 **48.3 tok/s**。首 token 延迟 0.12–0.24s，体感上几乎是秒回。冷启动第一次加载模型约 20.9s，之后都在缓存里。

这个速度对 30B 稠密模型来说相当能打。原因在于 INT4 量化 + 投机解码的组合：草稿模型先猜，主模型批量验证，把逐 token 的串行瓶颈打散了。

### 3.2 长上下文 needle

用随机验证码插在文档 55% 位置，测三档长度：

| 上下文长度 | 验证码 | 结果 | 首 token 延迟 |
| --- | --- | --- | --- |
| ~16K token | 8 位随机串 | 命中 | 33.2s |
| ~33K token | 同上 | 命中 | 69.4s |
| ~67K token | 同上 | 命中 | 135.5s |

三档全部命中，模型确实能在长文档里准确捞针。但要诚实说明两点：

1. 官方标称 1M+ 上下文，我这次只验证到 67K token，更长的没有实测，不替它背书；
2. 长上下文的代价在 prefill——67K token 的首 token 要等 135 秒。这是纯计算量决定的，跟量化无关。真要用长文档，得把客户端超时调到 3 分钟以上。

### 3.3 图片理解

丢了一张带文字的封面图进去，模型准确读出了标题、副标题和作者行，连"勘误版"这种小字都没漏。视觉链路（mmproj + 主模型）工作正常。

## 四、值得注意的几个细节

**默认开 thinking。** 不关的话，简单问题也会先吐一大段推理过程，128 token 的输出上限全被推理吃掉，真正答案一个字没有。调用时记得显式传 `enable_thinking: false`。

**INT4 而非 NVFP4。** 官方提供两套量化：NVFP4 面向 Blackwell 等带原生 FP4 张量核的硬件；INT4（INT4 权重 / INT8 激活）面向有原生 INT8 运算的硬件，Apple M5+ 神经网络引擎正是目标之一。我这台 M3 Ultra 走 INT4 这套，属于官方推荐路径。

**模型体量。** 30B 稠密模型 + 视觉编码器，INT4 量化后主权重 15GB，加上草稿和视觉塔共约 23GB。256GB 统一内存的机器毫无压力；如果是 32GB 或 64GB 内存的 Mac，加载会有困难，建议先算清楚内存余量。

## 五、结论

Muse Glimmer 1.5 在 Mac Studio 上的本地部署是**可用且好用**的：

- 安装不复杂，但必须把 assistant 草稿一起装，否则 Splash 引擎拒绝启动；
- 48 tok/s 的生成速度，对 30B 多模态模型而言是实用级；
- 67K token 内的长上下文检索稳定，超过这段没实测，谨慎对待 1M 标称；
- 图片理解过关，视觉链路即插即用。

Apache 2.0 协议也友好，想本地跑一个能看图、能写代码、上下文够长的模型，这套组合值得放进候选清单。

---

*测试环境：Mac Studio M3 Ultra / 256GB 统一内存 / oMLX 0.8.7 / Muse-Glimmer-1.5-30B-INT4-Q4_K，数据为 2026-12-21 本地实测。*
