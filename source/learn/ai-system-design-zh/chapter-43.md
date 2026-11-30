## 成本优化

AI 很昂贵。成本优化是一项日常活动。

降低成本的常见方法：

<a id="1-use-a-cheaper-model-when-possible"></a>
### 1. 尽可能使用更便宜的模型

把简单的查询路由到更便宜的模型（如 Haiku），只对困难的查询使用昂贵的模型（如 Opus）。

<a id="2-use-prompt-caching"></a>
### 2. 使用提示词缓存

对于很长的系统提示词，提示词缓存最多可降低 90% 的输入成本。

<a id="3-use-semantic-cache"></a>
### 3. 使用语义缓存

对于重复出现的问题，语义缓存直接返回已保存的答案，完全不调用 LLM。

<a id="4-shorter-outputs"></a>
### 4. 更短的输出

通过提示词指令（如「用 2 句话回答」）或硬性限制（`max_tokens`）来训练用户，让输出保持简短。输出 Token 通常比输入 Token 贵 4 到 5 倍。

<a id="5-self-host-smaller-models"></a>
### 5. 自托管更小的模型

对于高量低难度的任务（如短文本的分类或摘要），在我们自己的 GPU 上自托管一个小模型。在规模化场景下，固定的 GPU 成本可能比按 Token 计费的 API 成本更便宜。

<a id="6-batch-inference"></a>
### 6. 批量推理

对于非紧急的任务（如隔夜批处理），使用批量 API（OpenAI batch、Anthropic batch）。这些通常比实时 API 便宜 50%。

<a id="7-better-retrieval-for-rag"></a>
### 7. 更好的检索（针对 RAG）

一个好的 RAG 只检索相关的块，这样 LLM 要读的内容更少。糟糕的 RAG 会塞入过多的上下文，既慢又贵。

我个人认为，成本优化是一种习惯，而不是一次性的任务。要像看待延迟一样看待成本看板，并根据我们的使用场景来运用这些杠杆。

成本优化是一项永无止境的工作。每个团队都有一个人每天盯着成本看板。

<a id="multi-tenancy"></a>
