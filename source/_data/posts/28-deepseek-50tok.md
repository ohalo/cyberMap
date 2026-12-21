---
title: Mac Studio M3 Ultra 跑 DeepSeek-V4.1-1214，稳定 50 tok/s
date: 2026-12-16
category: 本地部署
tags: DeepSeek,Mac Studio,oMLX,MoE
summary: DeepSeek-V4.1-Flash 在 M3 Ultra 上稳定 50 tok/s 的部署实录。
slug: 28-deepseek-50tok
order: 28
---
## 结论先行

DeepSeek-V4.1-Flash-1214 在 Mac Studio M3 Ultra（256GB）上能稳定跑到 **50 tok/s**，日常问答和推理完全够用。

## 配置

| 项目 | 值 |
| --- | --- |
| 模型 | DeepSeek-V4.1-Flash-1214 |
| 量化 | oQ2.5h-mtp / oQ4e-mtp |
| 引擎 | oMLX |
| 实测速度 | 约 50 tok/s |

## 实测数据

从 oMLX 的 usage 统计看：

- prompt_tokens 约 2563 万（累计）；
- completion_tokens 约 16 万（累计）；
- 请求数 180 次；
- cached_tokens 约 2512 万（缓存命中率高）。

高缓存命中是长会话场景的常态，也说明 KV cache 复用工作正常。

## 与 Qwen4 的对比

同为 MoE 模型，DeepSeek-V4.1 在这台机器上的速度（50 tok/s）低于 Qwen4-35B-A3B（100–200+）。原因主要在激活参数规模和投机解码支持度上。选型时按任务定：需要 DeepSeek 的推理特性就用它，追求速度 Qwen4 更优。

> 数据来源：2026-12-16 实测日志；oMLX stats.json。
