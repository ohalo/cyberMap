---
title: Ollama vs oMLX：同一个模型，为什么差出 45 tok/s？
date: 2026-12-10
category: 引擎对比
tags: Ollama, oMLX, 投机解码
summary: 不是机器不行，是框架没开投机解码。
slug: 02-Ollama-vs-oMLX
order: 2
---
> 实测环境：Mac Studio M3 Ultra / 60 核 GPU / 256GB 统一内存
> 模型：Qwen4-35B-A3B（MoE，35B 总参数只激活 3B）
> 测试日期：2026-12-10

## 结论先行

**不是机器不行，是框架没开投机解码。**

同一个 Qwen4-35B-A3B，Ollama 跑 70 tok/s，oMLX 跑 115.6 tok/s——差出 65%。而 oMLX 官方在同一台机器上的公开基准能到 138.9 tok/s。差距不在硬件，在三个配置开关上。

## 实测数据

| 方案 | 速度 | 投机解码 | 内存 |
|---|---|---|---|
| Ollama nvfp4 | 70 tok/s | 无 | ~35GB |
| oMLX 0.8.5 + MTP（PLE offload 开） | 105.8 tok/s | Lightning MTP | 22.75GB |
| oMLX 0.8.5 + MTP（offload 关） | **115.6 tok/s** | Lightning MTP | 36.4GB |
| oMLX 官方同机基准（code_python） | 138.9 tok/s | MTP | 34GB |

GPU 利用率 98.7%——计算瓶颈，说明框架把硬件跑满了。

## 差距从哪来：三个开关

### 开关一：投机解码（MTP）—— biggest 差距来源

Ollama 的 nvfp4 量化版本**没有开投机解码**，逐 token 串行生成。oMLX 的 Lightning MTP 让模型自带的预测头一次"猜"一串 token，大模型一次前向并行验证，猜对就全收。

原理上这是无损的——输出和不开完全一致，速度翻倍。

### 开关二：`mtp_fixed_depth` 默认值是坑

oMLX 默认把 MTP 头自回归串成 3 个 token 去猜。但 Qwen4 的 MTP 头只有 1 层，串成 3 个反而让 verify 变宽掉速。

**固定成 1，实测比默认快约 20%。**

```json
"mtp_fixed_depth": 1
```

### 开关三：PLE SSD offload 的取舍

`qwen4_ple_ssd_offload: true` 把 12.8GB 的 n-gram 表丢到 SSD，内存从 36GB 降到 21.5GB——但速度降约 10%。

256GB 内存的机器完全不需要省这 13GB，**直接关掉**：

```json
"qwen4_ple_ssd_offload": false
```

内存紧张的用户再开。

## 那 138.9 和 115.6 的差距呢？

oMLX 官方基准用的是特定 context profile（code_python / code_mixed），会触发匹配的 Metal 内核，MTP 接受率更高。实测用的默认 profile 不同，速度会波动在这个区间。

**实际对话中，速度落在 105–139 tok/s 都正常。**

## 什么时候选 Ollama

- 你只想要"能跑就行"，不想折腾配置
- 你的内存紧张（Ollama 的 nvfp4 更省）
- 你用的是 NVIDIA 显卡（那是另一条路线，本文不涉及）

## 什么时候选 oMLX

- 你想要 100+ tok/s 且稳定
- 你有 32GB 以上统一内存
- 你能接受改一次配置文件

## 完整配置（已验证生效）

```json
{
  "trust_remote_code": true,
  "mtp_enabled": true,
  "mtp_fixed_depth": 1,
  "qwen4_ple_ssd_offload": false,
  "enable_thinking": false,
  "temperature": 1.0
}
```

`trust_remote_code: true` 是必需项，不开直接加载失败。

---

*本文数据来自真实实测，配置文件和启动命令已固化。完整实测数据与配置模板见 cyberMap（https://cybermap.halo26812.eu.org/）。*