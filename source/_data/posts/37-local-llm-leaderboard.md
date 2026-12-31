---
title: 27 个本地模型实测：最强量化版只差 API 1.6 分
date: 2026-12-31
category: 量化对比
tags: 本地大模型,量化,DeepSeek,榜单实测,HuggingFace
summary: 27 个本地与 API 模型在 DeepSWE 与 Terminal-Bench 上实测：1bit 量化 82.1 分逼近 API 83.7，附按内存选型表。
slug: 37-local-llm-leaderboard
order: 37
---
（本文配图与图表见公众号原文；站内为纯文字版。）

Hugging Face 上有个叫 **Local LLM Leaderboard** 的 Space（作者 OpenEvals），干了一件很「笨」也很稀缺的事：把同一模型的不同量化版本、不同推理引擎，连同 API 满血版，塞进同一套 agent 基准里真跑一遍，再按统一的「智能指数」排名。

页面数据更新于 **2026-12-31 09:04（GMT+8）**。下面是我截的关键页面，以及把数据重新核对后的结论。

## 先说结论

- **第一是 API，本地量化版几乎打平。** DeepSeek-V4.1-Flash FP8（API）83.7 分；本地 llama.cpp 跑的 UD-IQ1_S、UD-Q2_K_XL 都是 82.1 分。按作者的配对检验，前 3 名统计上**打平**（第 1 与第 2 的差值 95% 区间为 −2.76 ~ +6.03）。
- **最划算的是 NemoChonk-Nano-95B-A7B UD-Q4_K_XL**：77.3 分，统一内存 56.7GB，文件 53.4GB。
- **内存效率冠军是 Muse Glimmer 1.5 30B**：13.4GB 文件、15.8GB 统一内存拿到 73.3 分，比 36.6GB 文件的 Qwen4-35B-A3B（63.6）高近 10 分。
- **量化方案比位宽更重要**：同为约 232GB 的 1bit 级文件，UD-IQ1_S 82.1 分，GSQ-RCO IQ1_M 73.7 分，差 8.4 分。
- **本地不等于便宜**：按 H200 每小时 5 美元折算，DeepSeek 本地量化版每题 2.76 美元、耗时 66.7 分钟；API 版每题 0.94 美元、4.2 分钟。

## 它测的是什么

一句话：**你下载到的那份文件，才是它测的东西。**（页面原话：The artifact you download is what we test.）

- **两个基准各占 50%**：DeepSWE（113 题，真实开源仓库里修 bug、实现功能，隐藏测试判分，agent 无网）+ Terminal-Bench 2.1（88 题，Linux 终端里的真实任务）。
- **同一套 agent**：Pi 1.10.0，262,144 token 上下文，任务时限放宽到 2.5 倍，采样按各模型卡的推荐。
- **推理强度拉满**：每个模型用官方支持的最高档（DeepSeek、NemoChonk 是 max；Qwen4、Muse、Qwen3.8 是 xhigh；Hy4.1 是 high）。
- **每题 1~3 次尝试**取平均；超时、超上下文、超输出都算失败（0 分）；基础设施故障重跑一次。
- **只测 agent 能力**：写代码、用终端干活；聊天、写作、多模态不在里面。

指数 = 0.5 × DeepSWE 通过率 + 0.5 × Terminal-Bench 2.1 得分。

## 前 10 名

| 排名 | 模型（量化） | 文件 | 统一内存 | 指数 |
| --- | --- | --- | --- | --- |
| 1 | DeepSeek-V4.1-Flash FP8（API） | — | — | 83.7 |
| 2 | DeepSeek-V4.1-Flash UD-IQ1_S | 233.0GB | 124.2GB | 82.1 |
| 3 | DeepSeek-V4.1-Flash UD-Q2_K_XL | 334.8GB | 201.3GB | 82.1 |
| 4 | Mistral 5 Flash Preview（API） | — | — | 80.5 |
| 5 | NemoChonk-95B-A7B UD-Q4_K_XL | 53.4GB | 56.7GB | 77.3 |
| 6 | NemoChonk-95B-A7B GSQ-RCO IQ2_XXS | 28.1GB | 30.7GB | 74.5 |
| 7 | DeepSeek-V4.1-Flash GSQ-RCO IQ1_M | 231.6GB | 123.0GB | 73.7 |
| 8 | Muse Glimmer 1.5 30B GSQ-RCO IQ3_S | 13.4GB | 15.8GB | 73.3 |
| 9 | Muse Glimmer 1.5 30B Ora 2.5bpw | 8.9GB | 13.5GB | 73.1 |
| 10 | Muse Glimmer 1.5 30B NVFP4（vLLM） | — | — | 73.0 |

表中除标注 API / vLLM 的行外均为 llama.cpp；NemoChonk-Nano-95B-A7B、Muse-Glimmer-1.5-30B 的全名在表格里做了缩写。「统一内存」是运行所需的最低统一内存，口径为 **262k 上下文、embedding 与 n-gram 表放 SSD**；API 与 vLLM 行页面不给出该值，记为 —。文件是 GGUF 体积。注意页面上的 DeepSWE、Terminal-Bench 分数列只展示**第一次尝试**的结果，而指数取最多 3 次尝试的平均值，所以两列直接相加不一定等于指数。

## 三个值得记住的规律

### 一、1bit 量化，摸到了 API 的天花板

DeepSeek-V4.1-Flash 的 UD-IQ1_S 是个 233GB 的 1bit 级量化文件，跑出 82.1 分，离 API 的 83.7 只差 1.6 分。页面用配对 bootstrap 检验两两差距，结论是 **tied（打平）**：差值 1.49，95% 区间 −2.76 ~ +6.03。第 1 名真正显著甩开的第一个对手其实是第 4 名 Mistral 5 Flash Preview（80.5）；第 2 名从第 5 名 NemoChonk（77.3）起才算真正领先。

但也别只看分数：本地跑这份 1bit DeepSeek 用的是双 H200，35.7 token/s，每题 66.7 分钟；API 是 778.8 token/s，每题 4.2 分钟。

### 二、同一个体积，量化方案差 8 分

- DeepSeek UD-IQ1_S：233.0GB，82.1 分
- DeepSeek GSQ-RCO IQ1_M：231.6GB，73.7 分

体积几乎一样，分差 8.4 分。**谁做的量化、用什么方法，比「几 bit」这个数字更能决定结果。**

再看向下压的代价（同模型内部对比）：

| 模型 | 量化 | 文件 | 统一内存 | 指数 |
| --- | --- | --- | --- | --- |
| NemoChonk-95B-A7B | Q4_K_XL | 53.4GB | 56.7GB | 77.3 |
| NemoChonk-95B-A7B | IQ2_XXS | 28.1GB | 30.7GB | 74.5 |
| Qwen4-35B-A3B | Q4_K_XL | 36.6GB | 32.9GB | 63.6 |
| Qwen4-35B-A3B | IQ3_S | 29.9GB | 26.3GB | 61.8 |
| Qwen4-35B-A3B | IQ2_XS | 24.5GB | 21.0GB | 59.4 |
| Muse Glimmer 1.5 30B | IQ3_S | 13.4GB | 15.8GB | 73.3 |
| Muse Glimmer 1.5 30B | Ora 2.5bpw | 8.9GB | 13.5GB | 73.1 |

NemoChonk 体积砍掉 47%，只掉 2.8 分；Qwen4 体积砍掉三分之一，掉 4.2 分；Muse 从 13.4GB 压到 8.9GB（2.5bit），只掉 0.2 分。**低比特量化的代价远比想象小，前提是选对量化方案。**

### 三、小模型赢了更大的模型

Muse Glimmer 1.5 30B（dense）用 15.8GB 统一内存拿 73.3 分；Qwen4-35B-A3B（MoE，激活 3B）要 32.9GB 才 63.6 分。参数多、激活少，不等于 agent 任务更强——**架构、训练和量化的配合，比参数表上的数字更重要。**

## 按内存选：预算到分数的对照表

完整的两张散点图（指数 vs 显存、指数 vs 统一内存）见 Hugging Face 原页面与公众号原文。独显 PC 看显存，Mac 这类 CPU/GPU 共用内存池的机器看统一内存。

把两张散点图翻译成一张可以直接照着买的表（口径同上：262k 上下文、表放 SSD、单请求）：

| 统一内存下限 | 代表模型 · 量化 | 指数 |
| --- | --- | --- |
| 15.8GB | Muse Glimmer 1.5 30B · IQ3_S | 73.3 |
| 30.7GB | NemoChonk-95B-A7B · IQ2_XXS | 74.5 |
| 56.7GB | NemoChonk-95B-A7B · Q4_K_XL | 77.3 |
| 124.2GB | DeepSeek-V4.1-Flash · IQ1_S | 82.1 |
| 201.3GB | DeepSeek-V4.1-Flash · Q2_K_XL | 82.1 |

几个实操提示：

- **统一内存是模型和系统共用的**，上表只是模型侧下限，选机器要再给系统和其他应用留余量。15.8GB 的模型建议 24GB 起步；56.7GB 建议 64GB 起步但会很紧，宽裕些选 96GB；124.2GB 的 IQ1_S 在 128GB 机器上装不下系统开销，直接看 192GB / 256GB。
- **256GB 统一内存的 Mac Studio（M3 Ultra）刚好卡在甜点**：UD-IQ1_S（124.2GB）和 UD-Q2_K_XL（201.3GB）都装得下，前者还剩约 130GB，后者剩约 50GB。
- **「表放 SSD」是页面默认口径**。如果表放内存，DeepSeek IQ1_S 的统一内存需求会从 124.2GB 涨到 235.4GB。上下文短于 262k 时，KV cache 也会小很多。
- 榜上的速度是在 H200 / RTX PRO 6000 上测的，**不代表 Mac 的实际速度**；而且「表放 SSD」这种省内存模式的运行速度，作者没有测。

## 速度与成本：本地赢在哪、输在哪

- **API 快得多**：DeepSeek API 778.8 tok/s，本地 UD-IQ1_S 35.7 tok/s（双 H200），差 20 倍以上；Qwen4 API 290.3 tok/s，本地 Q4_K_XL 72.5 tok/s。
- **本地每题的 GPU 成本按 5 美元/小时折算**：DeepSeek 本地 2.76 美元 vs API 0.94 美元；Qwen4 本地 0.63 美元 vs API 0.08 美元。最便宜的本地选手是 Muse Glimmer 1.5 IQ3_S（0.38 美元/题），其次是 Qwen4 NVFP4（0.39 美元/题）。
- 结论：**纯看成本和速度，API 完胜**。本地的理由是隐私、离线、可自由改、不被限流。值不值，取决于你的数据能不能出门。

## 为什么这份榜值得信

- **数据可核对**：index.json、results.json、speed.json、tb21.json、tb41.json、ple.json、ties.json 都能直接下载，图表背后的分数、区间和 run 列表全公开。
- **失败不隐藏**：超时、超上下文、超输出算 0 分；基础设施故障重跑一次并单独标注；还没跑完 Pi 复测的 run 标成 prov.（临时）。
- **统计而不是拍脑袋**：每个分数带 95% 区间，相邻名次用配对 bootstrap 判断「是否真的领先」；两个量化如果统计上打平，只展示更小的那个。
- **明确写清不可比对象**：官方 DeepSWE 榜用 mini-swe-agent，模型卡分数也不是这套 harness，不能直接对照。
- **基础设施可复现**：代码开源在 GitHub（harbor-hf-jobs），全部跑在 Hugging Face Jobs 上，评测在 Harbor 沙箱里执行。

## 它测不到什么

- 只有 agentic coding 与终端任务，**不代表中文写作、聊天体验或多模态能力**。
- 27 个 run、13 个基座模型（其中 5 行是 API 参考），是一份当前样本，不是全集；部分微调版（如 ThinkingCap、Swift）按规则被折叠隐藏。
- 推理强度按官方最高档，日常低 effort 的体感和成本会不一样。
- 速度取自数据中心 GPU（通常并发 4 个请求），不是你的机器。
- v0.2 仍是 preview：权重、基准和尝试次数在 v1.0 前都可能调整。PLE、Terminal-Bench 4.1、AutomationBench 只是页面上的附加榜单，**不计入指数**。

## 最后

这份榜最值钱的地方不是「第一名是谁」，而是它把**量化掉多少分、省多少内存、慢多少、贵多少**放进了同一张表。想上本地大模型，先确定内存预算，再看统一内存那张图，基本不会选错。

原页面：huggingface.co/spaces/OpenEvals/local-llm-leaderboard
