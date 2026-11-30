## 推理优化

一旦我们的模型进入生产环境，我们仍然想让它更快、更便宜。现代推理服务器会组合使用以下技术。我们有一篇详细的博客介绍 [LLM 推理优化](https://outcomeschool.com/blog/llm-inference-optimization)，逐一讲解了所有这些技术。

为了便于你理解，我把每种技术有助于哪个阶段列成了表格。

| 技术 | 主要目标 | 改善什么 |
| --------------------- | ---------------------------------- | ------------------------------------------------------ |
| KV 缓存 | 解码（Decode） | 通过避免重复计算让解码更快 |
| 连续批处理 | 两个阶段 | 吞吐量（同时服务更多用户） |
| 分块预填充 | 其他用户的服务流畅度 | 防止长预填充阻塞正在进行的流式输出 |
| 前缀缓存 | 预填充（Prefill） | 首 Token 延迟（TTFT）（跳过冗余的提示词处理） |
| 分离式服务 | 两个阶段 | 在大规模下分别优化首 Token 延迟（TTFT）和每 Token 输出时间（TPOT） |
| 投机解码 | 解码（Decode） | 每 Token 输出时间（TPOT）（更快地生成 Token） |
| 分页注意力 | KV 缓存内存 | 吞吐量（更大的批次，更少的浪费） |

当我们想要更快得到第一个词时，我们关注预填充侧。当我们想要更快的流式输出或同时服务更多用户时，我们关注解码侧。

<a id="quantization"></a>
### 量化

模型把权重存储为 16 位或 32 位浮点数。[**模型量化**](https://outcomeschool.com/blog/how-does-model-quantization-work)把它们压缩到 8 位甚至 4 位。模型变得更小、更快，质量只有轻微下降。

例子：16 位的 Llama 70B 占用 140 GB。4 位时只占 35 GB。现在它能装进单张 A100，而不再需要两张。

量化也直接加速解码。记住，解码是受内存带宽限制的。权重更小意味着每个 Token 从内存中搬运的数据更少。

常见的量化格式：INT8、FP8、AWQ、GPTQ、[GGUF](https://outcomeschool.com/blog/how-does-gguf-work)。

<a id="continuous-batching"></a>
### 连续批处理

在朴素的配置中，推理服务器一个接一个地处理请求。GPU 的利用率很低。

在[连续批处理](https://outcomeschool.com/blog/continuous-batching-in-llms)中，服务器同时处理许多请求，在每一步都把它们打包在一起。一个请求一结束，新请求就填补它在批次中的位置。GPU 始终保持忙碌。

朴素批次与连续批处理的差异如下所示：

```
Naive batching (the whole batch waits for the slowest request)

   Step 1:  [ R1  R2  R3  R4 ]    all four generating tokens
   Step 2:  [ R1  R2  R3  R4 ]    R3 finishes its last token
   Step 3:  [ R1  R2  --  R4 ]    R3's slot now wasted
   Step 4:  [ R1  --  --  R4 ]    R2 finishes, slot 2 also wasted
   Step 5:  [ --  --  --  R4 ]    R1 finishes, only R4 remains
   Step 6:  [ R5  R6  R7  R8 ]    R4 finally finishes; new batch starts


Continuous batching (vLLM-style)

   Step 1:  [ R1  R2  R3  R4 ]    all four generating tokens
   Step 2:  [ R1  R2  R3  R4 ]    R3 finishes
   Step 3:  [ R1  R2  R5  R4 ]    R5 fills the slot immediately
   Step 4:  [ R1  R6  R5  R4 ]    R2 finishes -> R6 fills it
   Step 5:  [ R7  R6  R5  R4 ]    R1 finishes -> R7 fills it
            ...                    GPU stays full at every step
```

这是推理优化中最大的一项收益。vLLM 之所以出名，正是因为它把连续批处理做得非常好。

<a id="speculative-decoding"></a>
### 投机解码

[**投机解码**](https://outcomeschool.com/blog/speculative-decoding)是一种技术：我们先快速猜测接下来的几个 Token，然后让大模型在一次运行中验证所有这些猜测。我们用一个小而快的模型（草稿模型）预测接下来的几个 Token，然后由大模型（目标模型）一次性验证它们。大多数情况下，小模型猜得对，于是我们省下了多次大模型的运行。

为什么这行得通？因为解码是受内存带宽限制的。一次前向传播检查 4 个 Token，成本几乎和生成 1 个 Token 一样，因为主要开销是从内存中读取权重，而不是计算本身。

流程如下所示：

```
Step 1: Small draft model proposes K tokens (fast)

   Draft model -> "The cat sat on"      (K = 4 tokens, cheap)


Step 2: Big model verifies all K tokens in ONE forward pass (in parallel)

   Big model  -> [verify "The"] [verify "cat"] [verify "sat"] [verify "on"]
                     accept        accept        reject         (skip)
                                                   |
                                                   v
                                       Big model's correction: "ran"


Step 3: Keep the accepted prefix + the correction

   Output: "The cat ran"      (3 tokens produced using 1 big-model pass)
```

在这里，我们可以看到只用了 1 次昂贵的大模型运行就生成了 3 个 Token，而不是 3 次。草稿正确的部分越长，节省就越大。

这让同一张 GPU 上的生成速度提升 2 到 3 倍。而且只要采用正确的接受规则（拒绝采样），输出质量就与单独使用大模型完全一致。

有几种生成猜测的方法：

- **草稿模型：** 来自同一系列的小模型提出 Token。这是经典做法。
- **[N-gram 投机](https://outcomeschool.com/blog/n-gram-speculation-in-llms)：** 完全不需要额外模型。它通过查找提示词中已经出现过的文本来猜测接下来的 Token。非常适合大量从输入中复制的任务，比如代码编辑、摘要和 RAG。
- **[Medusa](https://outcomeschool.com/blog/decoding-medusa)：** 在大模型本身上增加几个额外的头，每个头同时猜测一个不同的未来 Token。
- **[EAGLE](https://outcomeschool.com/blog/decoding-eagle)：** 在特征层面（模型内部的数值）而不是 Token 层面进行草稿，从而得到更准确的猜测。

**注意：** 当 GPU 有闲置算力时，投机解码的帮助最大，也就是在 batch size 较低到中等时。在非常高的 batch size 下，GPU 已经满负荷，收益会变小。

<a id="test-time-compute-inference-time-scaling"></a>
### 测试时计算（推理时扩展）

现在，让我们讨论让模型变得更聪明的最大变化之一。直到 2024 年，唯一已知的杠杆是把模型做得更大、训练得更久。到了 2026 年，我们有了第二个杠杆：在模型真正回答问题时，_在推理时_投入更多计算。这就是**测试时计算**或**推理时扩展**。

像 OpenAI 的 o1 和 o3，以及 DeepSeek-R1 这样的[大型推理模型（LRM）](https://outcomeschool.com/blog/large-reasoning-models)，是首批大规模使用这一方法的模型。它们每次查询生成的 Token 比普通聊天模型多 10 到 100 倍，其中大部分是模型在回答之前产生的隐藏"思考"Token。结果是：在相同模型规模下，难题（数学、代码、科学）上的质量大幅提升。

有三种常见模式：

- **顺序扩展：** 模型在回答前一步一步地思考，越来越长。这正是推理模型内部所做的。
- **并行扩展：** 并行多次运行模型并挑出最好的（或对结果投票）。适用于能验证答案的场景（能通过测试的代码、数学证明）。
- **混合扩展：** 两者结合。生成许多并行的思维链，然后挑出最一致的那一个。

这三种模式如下所示：

```
Sequential scaling (one long thinking chain)

   Question --> [think... think... think... think...] --> Answer


Parallel scaling (many short chains, vote or pick best)

   Question --+-> [think...] --> Answer 1 --+
              |                              |
              +-> [think...] --> Answer 2 --+--> Pick best / Vote --> Answer
              |                              |
              +-> [think...] --> Answer 3 --+


Hybrid scaling (many long chains, most consistent wins)

   Question --+-> [think long...] --> Answer 1 --+
              |                                   |
              +-> [think long...] --> Answer 2 --+--> Most consistent --> Answer
              |                                   |
              +-> [think long...] --> Answer 3 --+
```

系统设计上的影响：

- **推理需求暴增。** 行业预测显示，到 2026 年推理需求将远超训练需求（一些硬件厂商给出 100 倍甚至更多）。我们需要围绕推理而非训练来规划 GPU 容量。
- **批处理变得更难。** 一个推理请求可能生成 50,000 个输出 Token。把它和 200 Token 的聊天请求混在同一个批次里会毁掉吞吐量。
- **两级硬件。** 如今许多团队会为普通聊天运行一个快速池，为推理查询单独运行一个池。
- **按请求预算。** 推理质量会随着思考增多而持续提升，但成本线性增长。生产系统会为每个请求设置 Token 预算，达到后就停止模型。
- **用户体验。** 推理延迟可能从 30 秒到几分钟不等。我们展示"思考中……"的加载动画，或在思考完成后再流式输出可见的答案。

要点很简单。2026 年最大的系统设计挑战不再是如何在训练上扩展，而是如何在不烧掉月度预算的前提下，给每个查询更多思考时间。

<a id="flash-attention"></a>
### Flash Attention

[Flash Attention](https://outcomeschool.com/blog/decoding-flash-attention) 是当今几乎每一个现代 LLM 内部最重要的优化之一。它计算的是 Transformer 已经在用的**相同**注意力，只是用一种更快、更省内存的方式。它不改变数学计算。它不改变结果。它只改变注意力在 GPU 上**如何**被计算。

简单说，**Flash Attention 就是同样的注意力，只是在 GPU 上用更聪明的方式计算。**

要理解为什么这很重要，我们得先理解 GPU 内存。GPU 有两种内存：

- **HBM（高带宽内存）：** 容量大但较慢。它能装下几十 GB，但读取速度相比计算速度来说很慢。
- **SRAM（静态随机存取存储器）：** 容量小但片上速度极快。从 SRAM 读取大约比从 HBM 读取快 10 到 20 倍，但它只能装下几百 KB。

把 HBM 想象成另一个楼层上的一座巨大图书馆，SRAM 则是我们面前的一张小桌子。走到图书馆要花时间。在桌子上阅读是瞬间完成的。

标准注意力会在 HBM 中创建一个巨大的 N×N 注意力分数矩阵，其中 N 是 Token 数量。对 4,000 个 Token 来说，那是 1600 万个条目；对 100,000 个 Token 来说，是 100 亿个条目。随后，在 softmax 和 V 乘法发生时，同一个矩阵又被读回、写回、再读一遍。GPU 并不是算得慢——它大部分时间都在等待数据从慢速内存中送达。

Flash Attention 说：**既然如此，为什么还要把巨大的 N×N 矩阵存在 HBM 里？让我们用能装进 SRAM 的小块（分块，tiling）来计算注意力，永远不把完整矩阵写回 HBM。** 它用了一个叫**在线 softmax** 的巧妙技巧，通过跟踪运行中的最大值和总和来逐块计算 softmax，最终结果与标准 softmax 完全相同。

让我们用 4,000 个 Token 的真实数字来直观感受一下：

- **标准注意力：** 在 HBM 和 SRAM 之间搬运约 6400 万个条目
- **Flash Attention：** 搬运约 1700 万个条目

这大约少了 4 倍的数据搬运量，而且序列越长，差距越大。对于长序列，Flash Attention 通常比标准注意力**快 2 到 4 倍**，并且输出**完全相同**。没有任何质量损失。这正是如今长上下文窗口成为可能的原因。**Flash Attention 2** 和 **Flash Attention 3** 通过在现代硬件上更好地利用 GPU，把这一点推向了极致。

我个人认为，Flash Attention 是现代 AI 中最优雅的系统工程作品之一。它采用相同的数学，保持相同的结果，却仍然让一切在同一硬件上运行得快得多。它让我们的生活更轻松。

<a id="mixture-of-experts-moe"></a>
### 混合专家（MoE）

[混合专家](https://outcomeschool.com/blog/mixture-of-experts)是一种架构技巧，让我们能构建巨大的模型，而无需付出完整的推理成本。如今许多最强大的 LLM——Mixtral、DeepSeek-V3，以及若干前沿模型——内部都使用了 MoE。

简单来说：

**混合专家 = 许多小的专家网络 + 一个决定使用哪些专家的路由器。**

可以把它想象成一家医院。医院里不是只有一位医生看所有病人。它有许多专科医生——心脏专家、皮肤专家、大脑专家。当一个病人走进来时，接待员（路由器）把他送到合适的专科医生（专家）那里。病人不需要见每一位医生。他们只见与自己问题相关的那些。

在 Transformer 内部，MoE 把[前馈](https://outcomeschool.com/blog/feed-forward-networks-in-llms)子层替换为**并列放置的许多小专家**——8 个、64 个，甚至 128 个专家。一个极小的**路由器**网络为每个 Token 给所有专家打分，并挑出 **top-k**（通常是 top-2）。只有被选中的专家运行。其他专家对这个 Token 保持空闲。

下面是一个路由器挑选专家的简单示意图。假设对这个 Token，路由器挑选了 **E3** 和 **E5**：

```
                          Token
                            |
                         Router
                            |
         +------+------+----+----+------+------+
         |      |      |         |      |      |
         v      v      v         v      v      v
        E1     E2   [ E3 ]      E4   [ E5 ]   ... E8
                      |                |
                      v                v
                    Out_3            Out_5
                       \             /
                        \           /
                         \         /
                       Weighted Sum
                         (Combined)
                             |
                             v
                          Output
```

只有被选中的专家运行。其余的保持空闲。最终输出是被选中专家输出的加权和，权重来自路由器的打分。

这意味着一个模型可以拥有巨大的总参数量，但每个 Token 只用其中一小部分。**Mixtral 8x7B** 有 8 个专家，总规模约 470 亿参数，但每个 Token 只有约 130 亿是激活的。这个模型跑起来像 13B 那样快，却像 47B 那样聪明。

对 AI 系统设计而言，MoE 之所以重要，是因为它改变了我们的成本和容量数字。我们要为**总参数**规划 GPU 内存（所有专家都必须加载到内存中），但计算预算由**激活参数**决定（每个 Token 只有被选中的专家运行）。于是我们获得了一个超大模型的聪明程度，却只付出一个小得多的模型的单 Token 计算成本。

<a id="model-distillation"></a>
### 模型蒸馏

现在，让我们看看另一种加速方式。到目前为止，我们讨论的都是让同一个模型跑得更快。还有另一个选择：用一个经过训练、能复制大模型行为的小模型来替换大模型。

这就是[**知识蒸馏**](https://outcomeschool.com/blog/how-does-knowledge-distillation-work)（或简称蒸馏）。

简而言之，**蒸馏训练一个小的"学生"模型去模仿一个大的"教师"模型。**

流程很直接。首先，我们选一个又大又昂贵的教师模型（比如 GPT-5.5 或 Claude Opus 4.8）。然后，我们喂给它大量提示词，记录下答案和软概率。之后，我们训练一个小模型，让它在相同输入上产生相同的输出。最后，我们把学生模型部署到生产环境。

学生模型小得多（通常小 10 到 100 倍）、便宜得多、也快得多。对狭窄任务，学生模型能达到或非常接近教师模型的质量。DeepSeek-R1 的蒸馏版本是近来一个著名的例子——它们在一些基准上接近了 GPT-4 级别的推理能力，而模型小到能在笔记本电脑上运行。

蒸馏与量化不同。量化保留同一个模型，只是缩小其权重的精度。蒸馏则创造出一个全新的、更小的模型。

什么时候用蒸馏：

- 我们有一个高流量、狭窄的任务（分类、摘要、抽取）。
- 大模型的单 Token 成本太高。
- 我们想在边缘设备上运行模型。
- 我们需要可预测的、低延迟。

需要注意的地方：蒸馏只对狭窄任务效果好。小学生在完整能力范围上无法匹配大教师。如果我们需要通用智能，还是坚持用大模型。

<a id="grouped-query-attention-gqa"></a>
### 分组查询注意力（GQA）

在标准的[多头注意力](https://outcomeschool.com/blog/multi-head-attention-in-transformers)中，每个注意力头都有自己的 Q、K 和 V。这对质量很好，但会让推理时的 KV 缓存非常大。对于一个有 64 个头、上下文为 100,000 Token 的模型，KV 缓存会变得巨大。

[分组查询注意力](https://outcomeschool.com/blog/grouped-query-attention)保留了相同的 Query 集合，但让多组头共享同一个 Key 和同一个 Value。这大幅缩小了 KV 缓存，同时把质量保持在非常接近多头注意力的水平。

简单说，**分组查询注意力通过让多组头共享 Key 和 Value，以小得多的 KV 缓存获得接近多头注意力的质量。**

这在生产中很重要，因为更小的 KV 缓存意味着同一张 GPU 可以用长上下文服务多得多的并发用户。

这些技术加在一起，正是现代推理服务器能以合理的成本和延迟服务 100 万 Token 上下文的原因。

<a id="fault-tolerance"></a>
