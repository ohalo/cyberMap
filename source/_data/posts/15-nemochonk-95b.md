---
title: Mac Studio 跑 95B 大模型：实测 77 tok/s
date: 2026-12-20
category: 本地部署
tags: NemoChonk,95B,oMLX,Mac Studio,MoE
summary: 95B MoE 模型在 M3 Ultra 上跑出稳定 70~77 tok/s，官方原生零补丁。
slug: 15-nemochonk-95b
order: 15
---
Mistral 放出了 NemoChonk-Nano-95B-A7B-Preview：95B 总参数、7B 激活的 MoE，主打长上下文和推理。手上的机器是 Mac Studio M3 Ultra + 256GB 统一内存——理论上装得下，但「装得下」和「跑得顺」之间，隔了整整一天的实验。

这篇记录全过程：走过的弯路、踩过的坑，以及最后那条真正干净的路。先说结论。

## 结论先行

- **能跑，而且不慢**。Mac Studio M3 Ultra（256GB）跑 NemoChonk 95B 的 4bit 量化版，官方原生 + Lightning MTP 实测稳定 **70~77 tok/s**，短输出可到 87+，日常问答和推理完全够用。
- **别走 Splash 引擎**。它不支持这个模型家族，这是引擎层的硬限制，不是配置问题。
- **最优解是 oMLX 0.8.7 + 官方 oQ4e-mtp 权重**：原生识别、原生 MTP、零补丁。
- 我在 0.8.6rc2 上用第三方补丁跑通过，但 0.8.7 出来后全部推翻重来——这个教训值得单独写一笔。

## 一、为什么是这对组合

Mac Studio M3 Ultra 跑大模型的核心优势不是算力，而是 **256GB 统一内存 + 约 546GB/s 内存带宽**。95B 模型 4bit 量化后约 58GB，权重能全部驻留内存，不需要像小内存机器那样来回 swap。这是 Mac 相对同价位 PC 真正吃得下的地方。

NemoChonk Nano 是 95B 总参数、7B 激活的 MoE，官方给的就是 MXFP4 精度的 safetensors。但要在 MLX 生态里跑，需要专门的量化格式——`mlx-community` 的 **oQ4e-mtp** 版本是官方适配的那个。

## 二、第一道墙：Splash 引擎跑不了

oMLX 有个 Splash 投机解码引擎，官方数据能给 Qwen 系列大幅提速。我最初的计划很自然：**Splash + NemoChonk 4bit**。

查完文档发现这条路根本不通。Splash 是「围绕模型打造」的引擎——每个支持的模型家族都配一个专门训练的草稿模型 + 针对该架构预编译的 Metal kernel。官方只支持 7 个家族：

- Qwen4-35B-A3B / Qwen3.8-27B / Qwen3.6-35B-A3B / Qwen3.5-122B-A10B
- Qwen3.8-Flash-Next / Flint / Inkling-2-Mini

没有 Mistral，没有 NemoChonk。三重证据：文档支持清单没有、二进制里搜不到 `mistral`/`nemochonk` 符号、oMLX 内置 `mlx_lm` 也没有对应模块。

这里有个特别容易误判的点：**Splash 说「支持 MXFP4 权重」不等于「支持任意 MXFP4 模型」**。前者是指已支持的架构可以用 MXFP4 格式，架构本身不在列表就是不行。

## 三、绕路：第三方补丁跑通了

既然 Splash 不行，就退回 oMLX 原生 MLX 引擎。当时的 0.8.6rc2 不认识 NemoChonk，需要打补丁。

找到社区两个分支：`dsif2012/mlx-lm@add-nemochonk` 和 `dsif2012/omlx@feat/nemochonk-support`，配 sh0wie 的 Q4-MLX 权重（49GB）。这一路踩了三个坑：

- **模型实现用错**：mlx-lm 的简版实现没有 `mtp` 字段，MTP 不生效；必须用 oMLX 的完整模型实现注册。
- **API 版本差异**：本机 mlx_lm 偏旧，缺 `mlx_lm.layers.*`，得新建一层兼容 shim。
- **缺 chat template**：仓库只有 `tekken.json`，API 直接报 400，补了 V15 `tokenizer_config.json` 才通。

跑是跑通了，17×23=391 正确，MTP 也显示 active。但代价很实在：改动了 `.app` 内部文件，oMLX 一升级就被冲掉，每次都得重打补丁。属于「能用，但不干净」。

## 四、峰回路转：0.8.7 官方原生支持

就在我以为要长期维护补丁时，oMLX 升到 **0.8.7**，官方原生支持了 NemoChonk（`model_type = mistral_large5`），还带 Lightning MTP。更巧的是，新版本正好修了补丁版踩过的两个坑（hot-cache-only 长 prompt 内存、`reasoning_effort` 映射）。

于是全部推翻重来，改走官方路线：

- 升级 oMLX 0.8.7（build 4352，官方签名 + 公证）
- 换官方权重 `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp`（58.44GB，12 分片）
- 删掉第三方权重和注入的补丁

日志确认：`mistral_large5 detected as mlx-vlm native text model`、`Lightning MTP (model_type=mistral_large5, active)`、`VLMBatchedEngine loaded`——全部原生，零补丁。

升级本身有个坑值得单独说：**从 DMG 安装 app 必须用 `ditto`，不能用 `cp -R`**。后者会丢掉签名元数据，Gatekeeper 直接拒绝启动，报 `code object is not signed at all`。这个坑隐蔽在「复制文件」这种看起来完全正常的操作里。

## 五、实测：速度到底怎么样

| 方案 | 权重 | 实测速度 |
|---|---|---|
| 第三方补丁（0.8.6rc2） | sh0wie Q4-MLX，49GB | 14~19 tok/s |
| 官方原生（0.8.7） | mlx-community oQ4e-mtp，58.44GB | **70~77 tok/s** |

正确性验证：17×23=391、125×8=1000、中文问答、精确指令 `HELLO_OQ_MTP_OK` 全部通过。

官方原生方案的速度是个惊喜。5 次连续测量稳定在 **71~77 tok/s**（客户端口径），oMLX 服务端日志记的纯生成速度是 **76~77 tok/s**，短输出（16 token）那次甚至到 **87.5 tok/s**。背后是 Lightning MTP 在起作用——日志显示每轮 cycle 平均吐 1.8~1.9 个 token，draft 接受率约 58%。

这里必须坦白一个我自己的测量教训：最早我用流式响应的 **chunk 数**当 token 数统计，得出「12 tok/s」的错误结论。实际上 MTP 一次 emit 会打包多个 token，chunk ≠ token。换成 `usage.completion_tokens` 的正确口径、并等机器上其它模型跑完后再测，才得到上面这个真实数字。**测速时口径错了，结论会错得离谱。**

对比社区参考的 81~95 tok/s（M4/M5 Max + Splash 专用 kernel），M3 Ultra 这个成绩已经很接近——考虑到这是通用 MLX 引擎而非专用 kernel，相当不错。日常对话几乎无感延迟，长文本生成也不再需要耐心等待。

## 六、踩坑清单

| 坑 | 现象 | 解法 |
|---|---|---|
| Splash 不支持 NemoChonk | 引擎拒绝加载 | 走 oMLX 原生 MLX 引擎 |
| `cp -R` 装 app | Gatekeeper 拒绝启动 | 用 `ditto` 从 DMG 拷贝 |
| 官方只认自己的权重 | `Model type nemochonk not supported` | 用 `mistral_large5` + oQ4e-mtp 权重 |
| 并发加载大模型 | 撞内存限制、服务端重启 | 测试串行，一次加载一个 |
| 删权重后幽灵条目 | `/v1/models` 仍列旧模型 | 清 `stats.json` 的 `per_model` 并重启 |
| thinking 吃满 token | 正文被 `[THINK]` 挤空 | `max_tokens` 留足余量 |

## 结语

一句话总结：**在 Mac Studio 上跑 95B 大模型，硬件早就不是瓶颈，生态适配才是。** 这次从第三方补丁绕回官方原生，最大的教训是——折腾第三方方案之前，先看一眼官方版本更新了没有。

如果你也想在家用 Mac 本地跑大模型，我的建议很直接：优先等官方原生支持，别急着打补丁。省下来的时间，比那点提早跑通的成就感值钱得多。

---

*实践环境：Mac Studio M3 Ultra（256GB 统一内存）/ macOS 27.2.1 / oMLX 0.8.7 / 2026-12-19*
