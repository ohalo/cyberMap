## LLM 快速回顾

在深入 AI 系统设计之前，先快速回顾一下 LLM 是什么。

LLM 代表**大语言模型（Large Language Model）**。它是一个接收文本输入并预测下一个 Token 的模型。它一遍又一遍地这样做，直到生成完整的响应。我们有一篇详细博客讲解[LLM 是如何工作的？](https://outcomeschool.com/blog/large-language-model-llm)。

文本并不是直接喂给模型的。它首先被拆成更小的片段，称为 **Token**。可以把它想象成一块巧克力。整块就是句子。我们掰下来的每一小块就是一个 Token。模型一次处理多个 Token。我们有一篇详细博客讲解 [LLM 中的分词](https://outcomeschool.com/blog/tokenization-in-llms)。大多数现代 LLM 使用 [BPE（字节对编码，Byte Pair Encoding）](https://outcomeschool.com/blog/bpe-in-llms)来完成分词。在英语中，一个 Token 大约相当于 4 个字符。所以像 "AI" 或 "Hello" 这样的短常见词是一个 Token。像 "Bangalore" 这样的长词是 2 个 Token。像 "ChatGPT" 这样的复合名称是 2 到 3 个 Token，具体取决于分词器。

LLM **一次生成一个 Token**。这称为[**自回归（autoregressive）**](https://outcomeschool.com/blog/autoregressive-models)生成，意思是模型不断把自己的输出作为新的输入喂回去。假设我们给模型这样的输入：

```
"I love"
```

模型看到 "I" 和 "love"，预测下一个 Token："teaching"。完整序列变成 "I love teaching"。模型现在看到 "I"、"love" 和 "teaching"，预测下一个 Token："AI"。完整序列变成 "I love teaching AI"。这个过程持续进行，一次一个 Token，直到模型决定停止。

在每一步，模型并不确定下一个 Token 是什么。它给每个可能的 Token 一个概率，然后从中选出一个。[Temperature](https://outcomeschool.com/blog/how-does-temperature-control-llm-output) 和 [Top-k 与 Top-p 采样](https://outcomeschool.com/blog/how-do-top-k-and-top-p-sampling-work)等设置控制着这个选择是如何发生的。这也是为什么同一个提示词可能给出不同输出，而这正是 AI 系统设计区别于普通系统设计的最大原因之一。

在内部，LLM 是一个 [Transformer](https://outcomeschool.com/blog/decoding-transformer-architecture)——由注意力层和前馈层堆叠而成。其中最重要的思想是**注意力机制**：每个 Token 把自己转换成三个向量——**查询（Query，Q）**、**键（Key，K）**和**值（Value，V）**——并用它们来判断哪些先前的 Token 对预测下一个 Token 最重要。我们有一篇详细博客讲解[注意力背后的数学——Q、K 和 V](https://outcomeschool.com/blog/math-behind-attention-qkv)，一步步推导其中的数学。

当我们使用 OpenAI、Anthropic 或 Google 这样的 API 时，我们发送一个提示词，然后收到一个流式响应，一次一个 Token。

LLM 的例子：GPT-5.5、Claude Opus 4.8、Gemini 3.5、Llama 4、Mistral。

如果我们想深入 LLM 内部——分词、位置编码、Q/K/V 矩阵、注意力、Transformer 架构、KV 缓存、分页注意力、混合专家——Outcome School 的 [AI 与机器学习课程](https://outcomeschool.com/program/ai-and-machine-learning)从零讲透了所有这些内容。

回顾就到这里。现在，进入真正的系统设计部分。

<a id="the-big-picture"></a>
