---
title: AI 芯片三兄弟②：TPU 凭什么撑起 Google 的算力
date: 2026-12-18
category: AI 硬件
tags: TPU,AI 芯片,Google,张量处理器
summary: TPU 用脉动阵列把矩阵乘法做到极致，是 Google 算力的底座。
slug: 12-chips-tpu
order: 12
---
2015 年，Google 就在自家数据中心部署了第一代 TPU，比 ChatGPT 早了七年。它不对外零售，却默默承担了搜索、翻译、AlphaGo，直到今天训练和运行 Gemini。

在三种芯片里，TPU 的路线最"偏科"：砍掉通用性，只把矩阵乘法做到极致。

## TPU 是什么：Tensor + Processing + Unit

Tensor 是数字网格。神经网络的绝大部分计算，本质上是网格与网格之间的乘加。TPU 就是为它专门定制的 ASIC（专用集成电路）。

它的核心是一个脉动阵列（MXU）：数据像流水线一样在阵列中逐级流过，每个周期完成一整排乘加，权重和中间结果反复复用，不必在寄存器之间倒腾。指令由编译器（XLA）提前排好，硬件控制逻辑做得非常简单——用设计上的"死板"换能效和面积。

第一代 TPU 只做推理；从第二代起支持训练。软件栈以 JAX 和 OpenXLA 为主，近几年补上了 PyTorch（TorchTPU 后端，2026 年进入预览）、vLLM 和 SGLang 推理引擎——生态短板正在补课。

## 硬数据：单芯片 192 GiB HBM，一个 Pod 9216 颗

以目前商用最新的第七代 Ironwood（TPU7x）为例，Google Cloud 官方文档给出的数字：

| 指标 | TPU v7 Ironwood |
| --- | --- |
| 单芯片 HBM 容量 | 192 GiB |
| 单芯片 HBM 带宽 | 7,380 GB/s |
| BF16 / FP8 峰值算力 | 2,307 / 4,614 TFLOPS |
| 单芯片核心 | 2 个 TensorCore + 4 个 SparseCore |
| 每个 Pod 芯片数 | 9,216 颗 |
| 单个 Pod 峰值算力 | 42.5 EFLOPS（FP8） |

单芯片 4,614 TFLOPS × 9,216 颗，正好对上官方口径的 42.5 EFLOPS。往前两代对比：v5p 是 95 GiB、2,765 GB/s、459 TFLOPS，每 Pod 8,960 颗；v6e Trillium 是 32 GiB、1,638 GB/s、918 TFLOPS，每 Pod 256 颗。从 Trillium 到 Ironwood，单芯片性能提升 4 倍。

架构细节也值得一提：Ironwood 采用双 chiplet 设计，每颗芯片其实是两块各带 96 GiB HBM 的小芯片；片间互联 ICI 双向带宽 1,200 GB/s，数据中心网络 100 Gbps。它同样有多级存储：HBM、片上 VMEM（SRAM）、主机内存与 PCIe 卸载。

同样算一笔解码的账：70B 参数 FP8 模型，7,380 GB/s ÷ 70 GB ≈ 105 token/s，是单请求的理论带宽上限。和 B200 的 8 TB/s（≈114 token/s）基本在一个量级。也就是说，TPU 单卡跑单用户的"快"，并不比 GPU 强——TPU 的强项从来不是这个。

## TPU 真正的护城河：把 9,216 颗芯片变成一台机器

GPU 是一张一张卖的，TPU 是按 Pod 交付的。一个 Ironwood Pod 里 9,216 颗液冷芯片通过 ICI 和光路交换（OCS）连成一台"大计算机"，模型可以在这台机器上整体切分。再往上，Google 称在 Pathways 调度下，单个集群最多能扩到 100 万颗 TPU 芯片。

规模带来的好处在训练和大规模推理上被放大：拓扑规整、通信可预测、故障可管理；Google 的算力、功耗和 TCO 可以按整个机柜优化，而不是让客户自己攒卡。

第八代在 2026 年 4 月已经发布，思路更进一步：第一次把训练和推理拆成两颗芯片。TPU 8t 主打大模型预训练，单超算集群 9,600 颗、216 GB HBM、6,528 GB/s、128 MB 片上 VMEM，官方口径 FP4 峰值 12.6 PFLOPS；TPU 8i 主打推理，288 GB HBM、8,601 GB/s，把片上 SRAM 提到 384 MB，并用了新的 Boardfly 拓扑，把 1,024 颗芯片规模下的网络直径从 16 跳降到 7 跳。同期还有面向机密推理的 8tx 与 8i Max。截至 2026 年 12 月，这些第八代系统在官方页面上仍标注"即将推出"（Coming soon）。

还有一条容易被忽略的消息：Google 在 2025 年 10 月宣布，Anthropic 将使用最多 100 万颗 TPU，预计 2026 年带来超过 1 GW 的算力，交易规模达数百亿美元。Google 还称 TPU 生态已有近 100 家客户。TPU 正从"自用芯片"变成对外部开放的算力平台——这是它在 2026 年最重要的变化。

## TPU 的边界

- 获取渠道有限：主要在 Google Cloud 上使用，或通过 Google 授权的合作渠道采购整机系统，不能像 GPU 一样随便塞进自己的服务器。
- 生态有迁移成本：JAX 和 XLA 是按 TPU 设计的，PyTorch 支持是近两年才补上的；想榨干性能还要写 Pallas 自定义算子、调 VMEM 缓冲。用惯了 CUDA 的团队需要重新学习。
- 同样受内存带宽约束：单用户解码的理论上限跟 GPU 差不多（见上面 105 对 114 token/s），TPU 的优势在规模化吞吐和每美元性能，而非单人响应速度。
- 最适合"大而整"的负载：超大模型训练、大 batch 推理、MoE 长上下文；小团队、频繁换模型、花样多的实验并不划算。

## 什么时候选 TPU

- 在 Google Cloud 上，且负载能适配 JAX/XLA（或愿意迁移）：大规模训练与推理优先考虑 TPU，等于用 Gemini 同款基础设施。
- 对成本敏感、规模大、能拿到数千至上万颗芯片规模的资源：TPU 的单位算力价格优势明显。
- 需要极致单用户延迟：请看第三篇 LPU。

一句话总结：TPU 不是"更快的 GPU"，它是把矩阵乘法、编译器和超大规模组网做到极致的专用机器；它赢在规模与单位成本，而不是单卡速度。

## 数据口径与来源

- Google Cloud 文档《TPU7x (Ironwood)》、TPU 机器规格对比表
- Google Cloud Blog：TPU 8t / 8i 发布（2026-04）、第八代 TPU 架构深潜
- Google 与 Anthropic 公告（2025-10）；Google Cloud TPU 产品页（客户数口径）
- NVIDIA H200 / B200 官方规格页（用于跨芯片对比）
- 口径：GiB 为 2^30 字节，GB 为 10^9 字节，按官方原文保留；峰值算力为厂商标称；理论 token/s 为 batch=1 的带宽上限，未计 KV cache 与有效带宽折损
