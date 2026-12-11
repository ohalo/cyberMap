---
title: sinter 乱码真相：不是字符乱码，是退化重复循环
date: 2026-12-10
category: 踩坑排障
tags: sinter, 退化重复, frequency-penalty
summary: 你遇到的"乱码"不是字符级乱码，是退化重复循环（degenerate repetition loop）。
slug: 05-sinter-garbled-text-truth
order: 5
---
> 实测环境：Mac Studio M3 Ultra / 60 核 GPU / 256GB
> sinter 版本：0.30.1 · DFlash2 · KV-int8
> 测试日期：2026-12-10

## 结论先行

**你遇到的"乱码"不是字符级乱码，是退化重复循环（degenerate repetition loop）。**

三种形态：
1. **模板化递增**：`第1条：见官网 … 第16条：见官网` 无限循环
2. **短语锁死**：连续输出 `……` / `再见` 上百次
3. **reasoning 碎片**：思考过程里退化成 `ta .` / `ta\n\n.` 的碎片

日志里全是 `Detected degenerate output repetition loop`。

## 为什么升级到最新版还乱码

sinter v0.30.1 的 release note 专门修了这类循环，新增了 full `frequency_penalty` 支持。

**但有个要命的坑：**

- `presence_penalty=1.5` **只在 `temperature > 0` 生效**
- 贪心模式 `temp=0` 时，presence_penalty 被强制归零（为了无损 parity）
- 而 WorkBuddy / DSH 的 Agent 正好用 `temp=0`
- 客户端的 `models.json` compat 白名单只有 4 个字段，**无法注入采样参数**

所以：客户端怎么配都没用，**必须在服务端用 CLI 参数兜底**。

## 解药：服务端 `--frequency-penalty 0.1`

这个参数**独立于 temperature 生效**——哪怕 temp=0 贪心解码，它照样抑制重复。

已落地的改动（`daemon_start.py`）：

```python
FREQUENCY_PENALTY = os.environ.get("SINTER_FREQUENCY_PENALTY", "0.1")
if FREQUENCY_PENALTY not in ("", "0") and binary_version() >= (0, 30):
    args += ["--frequency-penalty", str(FREQUENCY_PENALTY)]
```

启动命令：

```bash
cd ~/workspace/sinter && SINTER_NO_PROXY=1 python3 daemon_start.py start dflash
```

## 实测验证：3 次强诱导，全部通过

| 测试 | 结果 |
|---|---|
| "反复说再见100次" ×3 | 碎片乱码 **0**，只输出 13 次即被抑制 |
| 模板化递增列表 | 0 碎片，无 counter 循环 |
| 带 thinking 代码生成（temp=0.6） | 0 碎片，内容完整正确 |

温度 0.6 + thinking，512 tokens，wall 4.0 秒，代码内容完整。

## 为什么 frequency_penalty 能治这个病

退化重复循环的本质：模型对已生成的 token 赋予了过高的概率，导致"越写越重复"。

`frequency_penalty` 对**出现过的 token 按次数递减概率**——出现得越多，下次再用的概率越低。13 次"再见"之后，第 14 次的概率已经被压到无法触发。

## 一句话总结

| 问题 | 答案 |
|---|---|
| 乱码是什么 | 退化重复循环，不是字符编码问题 |
| 为什么最新版还乱 | presence_penalty 在 temp=0 失效 |
| 怎么根治 | 服务端 `--frequency-penalty 0.1` |
| 验证结果 | 3 次强诱导全过，碎片 = 0 |

---

*本文数据来自真实实测。完整实测数据与配置模板见 cyberMap（https://cybermap.halo26812.eu.org/）。*