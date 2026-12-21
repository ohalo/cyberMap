---
title: Qwen4 太慢？你可能少配了这一行
date: 2026-12-16
category: 配置实战
tags: Qwen4,配置,enable_thinking,oMLX
summary: 一行 enable_thinking:false，解决大部分"模型变慢"的错觉。
slug: 26-one-line-config
order: 26
---
## 结论先行

如果你觉得 Qwen4 突然变慢、输出变短、甚至"只吐了一半"，先检查一行配置：`enable_thinking: false`。

## 现象

oMLX 默认开思考模式。后果：

- 简单问题也先吐一大段推理过程；
- 输出 token 上限被推理吃光，真正答案一个字没有；
- 看起来像"模型退化"或"输出截断"。

本机实测数据：

- 短回答：13/15 token 是 reasoning；
- 400 词散文：256 token 里 254 是 reasoning。

## 解法

请求里显式传：

```
"enable_thinking": false
```

效果：reasoning token 从 22 降到 0，正文正常输出，速度体感明显提升。

## 延伸

这不是 Qwen4 独有的问题。很多新模型默认带 thinking，调用方如果不关，就会踩同样的坑。诊断方法：看 `usage.completion_tokens_details.reasoning_tokens`，如果占比很高，就是它。

> 数据来源：2026-12-12 实测日志；oMLX API 实测。
