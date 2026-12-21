---
title: MTP 是什么？Qwen4-35B 提速实操
date: 2026-12-17
category: 原理科普
tags: MTP,Qwen4,投机解码,实操
summary: MTP 是 Qwen4 自带的多 token 预测层，开对了才提速。
slug: 33-mtp-explain
order: 33
---
## 结论先行

MTP（Multi-Token Prediction）是 Qwen4 自带的多 token 预测层，约 2B，每步猜 3 个 token。它和 DFlash2 是两套机制，别混。

## 怎么生效

Qwen4 的模型结构里包含：

- 35B 总参数、每次激活 3B 的 MoE 主干；
- 20B 的 n-gram PLE 表（前缀预测）；
- 2B 的 MTP / DFlash 头（投机解码草稿）。

MTP 启用后，草稿头先猜 3 个 token，主模型并行验证，一个周期吐多个 token。

## 实操配置

在 oMLX 里，MTP 通过 `model_settings.json` 的 `mtp_enabled` 字段控制：

```
"mtp_enabled": true
```

配套注意：

- 模型权重里要有 MTP head（Qwen4 的 4bit 权重包含新版 MTP head）；
- 关掉 thinking（`enable_thinking: false`），避免 token 浪费在推理上；
- 深度（depth）不是照抄官方 3 就好。

## depth 的坑

本机实测：**depth 1 比 depth 3 快约 20%**。原因是在 3B 激活的 MoE 上，多猜 token 带来的 verify 成本大于收益。

官方 305 tok/s 的组合是 M5 Ultra + depth 3 + 更新版 MTP head + PLE 常驻内存。M3 Ultra 上照抄未必最优，要按自己的硬件实测。

> 数据来源：2026-12-11 / 12-18 实测日志。
