## 嵌入流水线

对于 RAG 和语义搜索，我们需要对大量文档做嵌入。

如果我们有一百万份文档，每份有 10 个分块，那我们就要计算 1000 万个嵌入。这是一个很大的批处理作业。

嵌入流水线如下所示：

```
Source Data (S3, DB, web)
    |
    v
Chunker (split documents into smaller pieces)
    |
    v
Embedding Model (compute embedding for each chunk)
    |
    v
Vector DB (store embeddings with metadata)
```

这条流水线作为后台批处理作业运行。我们使用：

- Apache Spark 或 Dask（用于跨多台机器并行处理海量数据集的框架）处理超大数据
- 像 Celery（用于 Python）或 BullMQ（用于 Node.js）这样的 Worker 队列处理中等数据
- 一个简单的脚本处理小数据

我们还要处理重新嵌入：

- 当源文档发生变化时，我们重新嵌入变化的分块。
- 当我们更换嵌入模型时，我们重新嵌入所有内容。

好的嵌入流水线是增量的。它只处理新增或发生变化的内容，而不是每次都处理整个数据集。

<a id="choosing-an-embedding-model"></a>
### 选择嵌入模型

现在，让我们挑选合适的嵌入模型。我们有一篇详细博客讲 [嵌入模型是如何工作的？](https://outcomeschool.com/blog/embedding-model)，解释了它如何把文本变成向量。嵌入模型决定了我们检索的质量。一个糟糕的嵌入模型意味着即便最好的向量数据库也只会返回垃圾。2026 年常见的生产选项：

- **Voyage AI（Voyage 4 Large）：** 目前在英语 RAG 质量的榜单上接近榜首。采用混合专家（MoE）架构，使服务成本明显低于同类稠密模型。当检索质量比成本更重要时，大多数严肃的 RAG 团队会转向 Voyage。
- **OpenAI（text-embedding-3-small / 3-large）：** 便宜、简单，对大多数应用已经够好。text-embedding-3-small 是主流提供商中最便宜的可行选项，每百万 Token 0.02 美元。
- **Cohere（embed-v4）：** 在 100 多种语言中有很强的多语言支持。现在是多模态的（文本 + 图像），因此我们可以把文本和图像嵌入到同一个空间。它具有任务类型嵌入（搜索查询、搜索文档、分类、聚类），让我们能针对特定任务做优化。还支持开箱即用的套娃维度。
- **Gemini Embedding 2：** 原生多模态（文本、图像、视频、音频和 PDF 全部映射到同一个共享嵌入空间）。质量强、定价好，默认 3072 维，支持截断到 768 / 1536 维。
- **BGE / Jina（开源）：** 当我们想要自托管或在意数据隐私时。BGE-M3 和 Jina v5 是热门选择。

<a id="matryoshka-embeddings"></a>
### 套娃嵌入（Matryoshka Embeddings）

一个值得了解的有用技巧。**套娃嵌入（Matryoshka Embeddings）**经过训练，使我们可以在不重新训练的情况下把它们截断到更小的维度。因此我们可以只存储一次完整的 3072 维嵌入，但在查询时只用前 256 或 512 维做快速的第一轮搜索，然后再用完整向量重排序。

这让我们获得了一个内存与质量之间的旋钮，而无需维护两个嵌入模型。OpenAI text-embedding-3 和 Cohere 都支持这一点。

一条好经验：根据任务类型、语言、预算和隐私需求来选择嵌入模型。更换嵌入模型意味着重新嵌入所有内容，所以这个决定分量很重。

<a id="ai-agents-and-agentic-systems"></a>
