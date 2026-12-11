---
title: llama.cpp 为什么被淘汰：90 tok/s 但内存涨到 49GB
date: 2026-12-10
category: 综合评测
tags: llama.cpp, 内存, MTP
summary: 跑分高不代表能用。
slug: 04-llama-cpp-why-dropped
order: 4
---
> 实测环境：Mac Studio M3 Ultra / 60 核 GPU / 256GB 统一内存
> 测试日期：2026-12-10（llama.cpp b12969 + MTP 头）

## 结论先行

**跑分高不代表能用。**

llama.cpp + MTP 头实测 90–116 tok/s，速度不算差。但它的内存会一路涨到 49GB——同样的模型，oMLX 和 sinter 都稳定在 36GB 常驻。

对 256GB 的机器来说 49GB 不算致命，但对 64GB / 128GB 的 Mac 用户，这就是"跑着跑着就崩"的根因。

## 实测数据

| 引擎 | 速度 | 内存 | 内存行为 |
|---|---|---|---|
| llama.cpp b12969 + MTP | 90–116 tok/s | **49GB（会涨）** | 持续增长，不回落 |
| oMLX 0.8.5 + MTP | 115.6 tok/s | 36GB | 常驻稳定 |
| sinter 0.30.1 + DFlash2 | 180–215 tok/s | ~36GB | 常驻稳定 |

llama.cpp 的内存增长来自 KV cache 的累积分配策略——长上下文场景下会持续吃掉可用内存，直到触发系统交换甚至 OOM。

## 为什么内存会涨

llama.cpp 的 KV cache 是按"最坏情况"预分配的：它假设你的上下文会一直涨到 max-seq，所以提前把显存/统一内存占住。

oMLX 和 sinter 都做了更精细的内存管理：
- oMLX：PLE 表可以 offload 到 SSD，KV cache 按需分配
- sinter：`--kv-int8` 把 KV cache 量化到 8-bit，内存直接减半

## 速度维度呢？

llama.cpp 的 90–116 tok/s 其实不丢人——比 Ollama 的 70 快，和 oMLX 的 115.6 接近。

**问题在于：它用内存换速度，而 Mac 的统一内存是稀缺资源。** 你花了 49GB 内存买到和 oMLX 一样的速度，这笔账不划算。

## 什么时候 llama.cpp 还值得用

- 你要跑 llama.cpp 生态的特定模型（某些 GGUF 只有 llama.cpp 支持）
- 你的机器内存充足（128GB+），且不需要跑多模型并存
- 你要交叉编译到 Linux / Windows（llama.cpp 跨平台最好）

**在 Mac 上跑 Qwen4 这类 MoE 模型，llama.cpp 已经不是最优解。**

## 一句话总结

| 维度 | 赢家 |
|---|---|
| 速度 | sinter（215） |
| 内存管理 | oMLX / sinter（36GB 常驻） |
| 跨平台 | llama.cpp |
| 开箱即用 | Ollama / oMLX |

llama.cpp 输在"速度不差但内存失控"——在统一内存架构的 Mac 上，这是硬伤。

---

*本文数据来自真实实测。完整实测数据与配置模板见 cyberMap（https://cybermap.halo26812.eu.org/）。*