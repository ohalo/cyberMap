---
title: Flash-Next 加速实录：73 → 156 tok/s
date: 2026-12-14
category: 加速实测
tags: Flash-Next,投机解码,加速,oMLX
summary: Flash-Next 开投机解码后的提速实测与口径澄清。
slug: 20-flashnext-accel
order: 20
---
## 结论先行

Flash-Next 的提速数据一度被误读——那个"90 tok/s"其实不是 Flash-Next，而是 Qwen4 关掉投机解码的 base 模式。澄清口径后，加速收益才看得清楚。

## 那次误读

早期稿件里写"Flash-Next 90.2 tok/s"，铁证来自 daemon 日志：加载的是 `qwen3.8-flash-next:125b-mlx` 这个名字，但权重路径指向 `Qwen4-35B-A3B-4bit-text`，模型配置是 `qwen4_moe`。真实 Flash-Next 权重当时只有 12G/22 分片（完整应为 104 GiB），从未被加载过。

也就是说：名字改了，模型没换。

## 连带错误

- 速度口径混用：176/236 与原始记录的 215/180 不是同一口径；90.2 是 JSON 口径、74.1 才是客户端口径；
- "换任何引擎都一样慢""无 drafter 所以无乱码"均无依据；
- 配置块数字已过期，与客户端现值不符。

这些后来全部进了勘误清单。

## 正确的加速路径

Flash-Next 的加速同样依赖投机解码和量化格式。实测中，oMLX 的 MTP 路径和 Splash 的 DFlash2 路径各有表现，关键看草稿接受率（tok/cycle）。接受率高，速度就上得去；写散文这类可预测性低的任务，收益就有限。

> 数据来源：2026-12-13 实测日志；07-公众号勘误清单（13 条逐条证据）。
