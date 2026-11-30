## 扩展 AI 系统

当流量增长时，我们需要进行扩展。

在常规系统设计中，扩展意味着更多的 CPU、更多的 RAM，或者更多的机器。

在 AI 系统设计中，扩展有更多花样，因为 LLM 非常庞大。像 Llama 70B 这样的模型甚至无法装进单个 GPU。我们需要把模型拆分到多个 GPU 上。

我们来看看不同的扩展方式。

<a id="vertical-scaling"></a>
### 纵向扩展

用更大的机器。在 AI 中，这意味着更大的 GPU。

示例：从 A100（80 GB）升级到 H100（同样是 80 GB 但更快），或者升级到 H200（141 GB）。

这种方法只在某种程度上有效。市面上最大的 GPU 仍然有限，大模型装不下。

<a id="horizontal-scaling"></a>
### 横向扩展

增加更多 GPU 机器，并在它们前面放一个负载均衡器。

示例：我们有 4 台推理服务器，每台在单个 A100 上运行 Llama 8B。负载均衡器把用户请求分发到这些服务器上。

这是最常见的扩展形式。当模型能装进一个 GPU 时，它效果很好。

<a id="tensor-parallelism"></a>
### 张量并行

当模型装不进一个 GPU 时，我们就在多个 GPU 上拆分模型本身。

示例：Llama 70B 以 16 位精度需要大约 140 GB。单个 A100 只有 80 GB。所以我们把模型拆分到 2 张 A100 上。每张 GPU 保存一半的模型权重。当前向传播发生时，各 GPU 通过 **NVLink**（NVIDIA GPU 之间的高速直连，比走普通网络快得多）彼此高速通信，计算出结果。

这被称为**张量并行**，因为我们把模型的张量（权重矩阵）拆分到多个 GPU 上。

<a id="pipeline-parallelism"></a>
### 流水线并行

在流水线并行中，我们把模型的不同层放到不同的 GPU 上。

示例：一个模型有 80 层。我们把第 1 到 40 层放在 GPU 1 上，把第 41 到 80 层放在 GPU 2 上。Token 先经过 GPU 1，再到 GPU 2。

这适合层数非常多的超大模型。

下面是两种并行方式的并排对比图：

```
Tensor Parallelism                         Pipeline Parallelism
(split each layer across GPUs)             (split layers across GPUs)

         Input                                    Input
           |                                        |
           v                                        v
   +--------+--------+                         +---------+
   | GPU 1  | GPU 2  |  layer 1                |  GPU 1  |   layers 1..40
   | weight | weight |  (weights split)        +---------+
   | half A | half B |                              |
   +--------+--------+                              v
           |                                   +---------+
           v                                   |  GPU 2  |   layers 41..80
   +--------+--------+                         +---------+
   | GPU 1  | GPU 2  |  layer 2                     |
   |  ...   |  ...   |                              v
   +--------+--------+                            Output
           |
           v
        Output
```

在张量并行中，各 GPU 在每一层内部相互通信。在流水线并行中，每张 GPU 先完成自己负责的层，再把 Token 传给下一张 GPU。对于超大模型，两者可以结合使用。

<a id="how-to-choose"></a>
### 如何选择

我们根据模型大小和流量来选择扩展策略：

- 小模型 + 低流量：一个 GPU 就够了。
- 小模型 + 高流量：用负载均衡器做横向扩展。
- 大模型 + 低流量：在单机内做张量并行（多个 GPU）。
- 大模型 + 高流量：对模型做张量并行 + 对流量做横向扩展。

<a id="auto-scaling-for-ai"></a>
