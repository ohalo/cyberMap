---
title: oMLX vs sinter：115 到 215 tok/s，DFlash2 强在哪
date: 2026-12-10
category: 引擎对比
tags: oMLX, sinter, DFlash2
summary: sinter 0.30.1 + DFlash2 实测 180–215 tok/s，比 oMLX 的 115.6 快近一倍。
slug: 03-oMLX-vs-sinter
order: 3
---
> 实测环境：Mac Studio M3 Ultra / 60 核 GPU / 256GB 统一内存
> 模型：Qwen4-35B-A3B + DFlash2 drafter（754MB，block=8）
> 测试日期：2026-12-10

## 结论先行

**sinter 0.30.1 + DFlash2 实测 180–215 tok/s，比 oMLX 的 115.6 快近一倍。**

但快不是白来的：oMLX 是图形界面 App，拖进去就能用；sinter 要手动写启动脚本、配 daemon、调防重复参数。

## 实测数据

| 引擎 | 单请求 | JSON decode（峰值） | TTFT | 内存 |
|---|---|---|---|---|
| oMLX 0.8.5 + MTP | 115.6 tok/s | — | — | 36GB |
| **sinter 0.30.1 + DFlash2** | **180 tok/s** | **215 tok/s** | ~178ms | ~36GB |

sinter 缓存命中 99%，p50 TTFT 178ms。

## 代差在哪：MTP vs DFlash2

### MTP（oMLX 用的）

模型自带的预测头。Qwen4 的 MTP 头只有 1 层，一次猜 1 个 token，大模型验证。

### DFlash2（sinter 用的）

**块扩散 drafter**——一次猜一整块（block=8），大模型并行验证整块。猜对 8 个就收 8 个，猜错回滚。

猜的块越大，并行度越高，速度上限越高。这就是 115 → 215 的来源。

**关键点：两者都是无损的。** 输出和不开投机解码完全一致，只是快慢差异。

## 代价是什么

### oMLX 的代价：速度天花板

MTP 头只有 1 层，猜 1 个验 1 个，上限就摆在那。官方同机基准 138.9（code_python profile），实际对话 105–139 波动。

### sinter 的代价：配置复杂度

- 要手动写 `daemon_start.py` 启动脚本
- 要配 `--frequency-penalty 0.1` 防乱码（下一篇文章细讲）
- 开机自启默认禁用，重启机器要手动拉起
- 没有图形界面，纯命令行

## 怎么选

**选 oMLX，如果你：**
- 想要开箱即用，不想碰命令行
- 115 tok/s 够用（写代码、日常对话完全流畅）
- 内存紧张时还能开 PLE offload 省 13GB

**选 sinter，如果你：**
- 追求 180+ tok/s 的极致速度
- 愿意花一次时间配好 daemon
- 主要跑长文本 / Agent 场景（TTFT 178ms 很重要）

## sinter 启动命令（已固化）

```bash
cd ~/workspace/sinter && SINTER_NO_PROXY=1 python3 daemon_start.py start dflash
```

实际进程参数：

```
--dflash ~/Models/Qwen4-Dflash2
--kv-int8
--presence-penalty 1.5
--frequency-penalty 0.1
--max-seq 1048576
```

`--frequency-penalty 0.1` 是防乱码的关键，下一篇专门讲。

---

*本文数据来自真实实测。完整实测数据与配置模板见 cyberMap（https://cybermap.halo26812.eu.org/）。*