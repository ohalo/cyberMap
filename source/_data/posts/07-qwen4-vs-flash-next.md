---
title: Qwen4 vs Flash-Next：同一个引擎，速度差一倍
date: 2026-12-10
category: 引擎对比
tags: Qwen4, Flash-Next, drafter
summary: 选模型先看有没有投机解码头（drafter）。
slug: 07-qwen4-vs-flash-next
order: 7
---
> 实测环境：Mac Studio M3 Ultra / 60 核 GPU / 256GB
> 引擎：sinter 0.30.1（控制变量：同一引擎、同一机器）
> 测试日期：2026-12-10

## 结论先行

**选模型先看有没有投机解码头（drafter）。**

同一个 sinter 引擎：
- Qwen4-35B-A3B + DFlash2：**180–215 tok/s**
- Qwen3.8-Flash-Next（base）：**90.2 tok/s**

差近一倍。根因不是模型大小，是 **Flash-Next 没有独立 drafter**，只能走 base 模式逐 token 串行解码。

## 实测数据

| 维度 | Qwen4 + DFlash2 | Flash-Next |
|---|---|---|
| 单请求 decode | **176 tok/s** | 90.2 tok/s |
| JSON decode（峰值） | **236 tok/s** | — |
| 缓存命中 | 99% | 99% |
| TTFT | ~178ms | ~193ms |
| Drafter | **有**（DFlash2，block=8） | **无**，base 模式 |
| 主模型权重 | 29GB（text-only） | ~19.8GB（4bit） |
| Drafter 权重 | 754MB | — |
| 是否达 140+ 目标 | **是** | 否（差一半） |

## 为什么 Flash-Next 慢

sinter 的 help 里列的模型类型包含 "Qwen3.5 / Qwen3.6 / Qwen3-Next Hybrid MoE"，但**没给 Flash-Next 配专门的加速头**。

没有 drafter → 只能逐 token 串行解码 → 吃不到"一次猜一串、并行验证"的红利 → 速度天花板就低一半。

**这不是 sinter 的锅，是模型本身没配 drafter。** 换任何引擎都一样慢。

## 那 Flash-Next 一无是处吗？

不是。它有自己的优势：

- **temp=0 下无乱码**：没有 drafter 就没有 draft token 污染循环检测器的问题
- **内存更省**：~19.8GB vs Qwen4 的 29GB + 754MB drafter
- **支持 reasoning effort 字段**：`supports_reasoning_effort: true`

适合场景：短问答、对乱码零容忍、内存紧张。

**不适合场景：长文本生成、Agent 循环、追求速度。**

## 怎么选

| 你的场景 | 推荐 |
|---|---|
| 长文本 / 写代码 / Agent | **Qwen4 + DFlash2** |
| 短问答 / 内存紧张 | Flash-Next |
| 想要 140+ tok/s | **Qwen4 + DFlash2**（唯一选择） |

## 一个反直觉的结论

**模型快不快，不看参数量，看有没有加速头。**

Flash-Next 的"Flash"名字暗示它快，但实测比 Qwen4 慢一半。Qwen4 的"4"也不是最新编号，但配了 DFlash2  drafter 后反而是速度之王。

**选模型的正确姿势：先查有没有 MTP / DFlash 头，再看参数量。**

## 当前生效配置（sinter）

```
模型 ID   qwen4
端点      http://127.0.0.1:8089/v1/chat/completions
主模型    ~/Models/Qwen4-35B-A3B-4bit-text      (29G)
drafter   ~/Models/Qwen4-Dflash2               (754M, block=8)
防重复    --frequency-penalty 0.1
上下文    maxInputTokens=1048576 / maxOutputTokens=65536
```

启动命令：

```bash
cd ~/workspace/sinter && SINTER_NO_PROXY=1 python3 daemon_start.py start dflash
```

---

*本文数据来自真实实测。完整实测数据与配置模板见 cyberMap（https://cybermap.halo26812.eu.org/）。*