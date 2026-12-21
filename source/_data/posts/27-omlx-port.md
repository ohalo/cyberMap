---
title: oMLX 配置：8000 和 /v1/chat/completions 差在哪
date: 2026-12-16
category: 配置实战
tags: oMLX,API,配置,chat-completions
summary: 端口和接口路径的配置差异，一次讲清 oMLX 的接入方式。
slug: 27-omlx-port
order: 27
---
## 结论先行

oMLX 的接入配置里，最容易搞混的是**服务端口**和**接口路径**：一个是"在哪"，一个是"调什么"。配错了不会报错，只会连不上或返回 404。

## 本机实际配置

| 项目 | 值 |
| --- | --- |
| 服务地址 | `http://127.0.0.1:8000/v1` |
| 接口 | `/v1/chat/completions`（OpenAI 兼容） |
| 鉴权 | Bearer，key 在 `~/.omlx/settings.json` 的 `auth.api_key` |
| 默认模型 | `Qwen4-35B-A3B-oQ4e-mtp` |
| 上下文 | 200000 / 输出 16384 |

## 常见坑

1. **鉴权方式**：oMLX 需要 Bearer token，不是无鉴权直连；
2. **timings 口径**：oMLX 的耗时在 `usage` 里（`time_to_first_token` 秒、`generation_tokens_per_second`），与 sinter 的 `timings.ttft_ms` / `decode_tok_s` 口径不同，跨引擎对比必须先归一化；
3. **路径前缀**：`/v1` 不能漏，直接打 `/chat/completions` 会 404。

## 归一化很重要

跨引擎对比速度时，先统一口径：

- oMLX：秒 + tok/s（服务端 usage）；
- sinter：毫秒 + tok/s（timings 字段）。

本机做过一次归一化后才发现，纯生成 sinter 比 oMLX 快 12–17%，而不是之前以为的差不多。

> 数据来源：2026-12-12 实测日志；oMLX settings.json。
