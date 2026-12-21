---
title: Qwen4 太慢？115 → 195 tok/s，提速实录
date: 2026-12-16
category: 加速实测
tags: Qwen4,提速,投机解码,配置
summary: 觉得 Qwen4 慢，多半是没开投机解码。一次完整提速实录。
slug: 25-qwen4-too-slow
order: 25
---
## 结论先行

"Qwen4 太慢"多半不是模型问题，是配置问题。开对投机解码，同一个模型从 115 提到 195 tok/s。

## 提速的三步

| 步骤 | 动作 | 效果 |
| --- | --- | --- |
| 1 | 确认模型支持投机解码（MTP / DFlash2） | 具备提速前提 |
| 2 | 加载对应的草稿模型 | 启用投机解码 |
| 3 | 关掉无关输出（thinking） | 避免 token 浪费在推理上 |

## 一个常见坑

oMLX 默认 `enable_thinking=true`。短回答时，13/15 token 全烧在 reasoning 上；400 词散文 256 token 里 254 是 reasoning，正文根本出不来。

请求级加 `enable_thinking: false` 可覆盖，reasoning token 从 22 直接降到 0。很多人以为"模型变快了"，其实只是不再把 token 浪费在看不见的推理上。

## 速度上限在哪

本机实测：

- sinter + DFlash2：158 tok/s（12-12 同口径）；
- oMLX + DFlash2：113–331 tok/s（看任务）；
- 纯散文：113–135 tok/s。

写散文上不去是 MoE + 投机解码的固有特性，换硬件收益有限。想要高数字，跑代码或重复文本。

> 数据来源：2026-12-12 / 12-16 / 12-18 实测日志。
