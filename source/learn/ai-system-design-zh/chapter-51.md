## 快速总结

让我们回顾一下所学内容：

- **AI 系统设计**建立在常规系统设计之上，但增加了一个新层：GPU、Token、流式响应、非确定性，以及每个请求上的真实成本。
- **推理服务器**是 AI 系统的核心。它在 GPU 上运行 LLM 并提供预测服务。**[vLLM](https://outcomeschool.com/blog/how-does-vllm-work)** 是默认选择。**[SGLang](https://outcomeschool.com/blog/how-does-sglang-work)** 最适合多轮对话和 RAG 工作负载。**[TensorRT-LLM](https://outcomeschool.com/blog/how-does-tensorrt-llm-work)** 在 NVIDIA 上最快。**[llama.cpp](https://outcomeschool.com/blog/how-does-llama-cpp-run-llms-on-everyday-hardware)** 可以在普通硬件上运行模型。
- **AI 硬件：**[GPU](https://outcomeschool.com/blog/how-does-a-gpu-work-for-deep-learning) 是默认选择，[TPU](https://outcomeschool.com/blog/how-does-a-google-tpu-work) 是 Google 的机器学习芯片，[LPU](https://outcomeschool.com/blog/how-does-an-lpu-work) 将模型保存在片上内存中，为单用户提供极快的速度。在写答案时，瓶颈是内存，而不是算力。
- AI 中的**延迟**有了新的维度：首 Token 延迟（TTFT）、每秒 Token 数（TPS）（或每 Token 输出时间（TPOT））以及吞吐量。成本按三类计费：输入、输出和推理 Token。
- **[预填充与解码](https://outcomeschool.com/blog/prefill-vs-decode-llm-inference-optimization)**是推理的两个阶段。预填充（Prefill）受计算限制，决定首 Token 延迟（TTFT）。解码（Decode）受内存限制，决定每 Token 输出时间（TPOT）。分块预填充和[预填充-解码分离](https://outcomeschool.com/blog/prefill-decode-disaggregation)可以避免二者相互争抢。
- AI 中的**扩展**在横向扩展之上还使用张量并行和流水线并行，并通过热池实现自动扩缩容，以及基于 Token 的负载均衡。
- AI 中的**缓存**有四种：[KV 缓存](https://outcomeschool.com/blog/kv-cache-in-llms)（由[分页注意力](https://outcomeschool.com/blog/paged-attention-in-llms)管理，并通过[KV 缓存压缩](https://outcomeschool.com/blog/kv-cache-compression)缩小）、[提示词缓存](https://outcomeschool.com/blog/how-does-prompt-caching-work)、[语义缓存](https://outcomeschool.com/blog/how-does-semantic-caching-work)和[嵌入缓存](https://outcomeschool.com/blog/how-does-an-embedding-cache-work)。每种都以不同方式节省成本。
- **[LLM 路由](https://outcomeschool.com/blog/llm-routing)**将每个查询发送到合适的模型。五种策略分别是：基于规则、基于分类器、基于嵌入、以 LLM 作为路由器，以及级联路由。
- **[向量数据库](https://outcomeschool.com/blog/how-does-a-vector-database-work)**使用[近似最近邻（ANN）搜索](https://outcomeschool.com/blog/how-does-approximate-nearest-neighbor-ann-search-work)存储和搜索[嵌入](https://outcomeschool.com/blog/what-are-embeddings)。大多数应用用 HNSW，内存紧张时用 IVF+PQ，索引放不进内存时用 DiskANN，十亿规模时用 ScaNN。
- **嵌入模型选择**是一个杠杆很高的决策。套娃嵌入（Matryoshka Embeddings）让我们无需重新训练即可截断维度。
- **RAG**是针对私有数据问答最常见的架构。文档解析、[分块](https://outcomeschool.com/blog/chunking-strategies-for-rag)、[混合搜索](https://outcomeschool.com/blog/how-does-hybrid-search-work)、[HyDE](https://outcomeschool.com/blog/how-does-hyde-work)、[重排序](https://outcomeschool.com/blog/how-does-a-reranker-work)和[ColBERT](https://outcomeschool.com/blog/decoding-colbert)能让 RAG 效果好得多。[智能体式 RAG](https://outcomeschool.com/blog/agentic-rag)让智能体驱动检索。[GraphRAG](https://outcomeschool.com/blog/graphrag)加入知识图谱来处理多跳问题。[无向量 RAG](https://outcomeschool.com/blog/vectorless-rag)让 LLM 像人读书一样浏览文档结构。
- **上下文窗口管理**使用截断、摘要、滑动窗口、[压缩整理](https://outcomeschool.com/blog/how-does-context-compaction-work)或分层记忆。[上下文工程](https://outcomeschool.com/blog/context-engineering)用来对抗上下文腐化、[中间信息丢失](https://outcomeschool.com/blog/lost-in-the-middle-problem-in-llms)和 RoPE 衰减。
- 对任何面向用户的聊天，**[流式响应](https://outcomeschool.com/blog/how-does-token-streaming-work)**都是必需的。我们使用 SSE 或 WebSocket。
- **异步处理和消息队列**用于处理耗时较长的 AI 任务，例如报告生成、文档索引、转录或长时间运行的智能体任务。
- AI 中的**限流**同时基于每分钟 Token 数、每分钟请求数、并发数和成本。
- **AI 网关**是所有 LLM 调用都经过的统一层。它在一个地方提供多供应商故障转移、集中式成本跟踪、限流、缓存、护栏和可观测性。
- **[AI 智能体](https://outcomeschool.com/blog/ai-agent)**等于 LLM 加指令加工具加记忆，再加一个[循环](https://outcomeschool.com/blog/ai-agent-loop)。LLM 推荐工具，我们的代码（即[运行框架](https://outcomeschool.com/blog/harness-engineering-in-ai)）来调用它们。常见模式包括 [ReAct](https://outcomeschool.com/blog/react-agent)、[规划-执行](https://outcomeschool.com/blog/plan-and-execute-agent)、[反思](https://outcomeschool.com/blog/reflection-agent)、[智能体式 RAG](https://outcomeschool.com/blog/agentic-rag)和[计算机操作智能体](https://outcomeschool.com/blog/how-do-computer-use-agents-work)。
- **[AI 编排](https://outcomeschool.com/blog/ai-orchestration)**是开发者定义的流程，而智能体是 LLM 定义的流程。[循环工程](https://outcomeschool.com/blog/what-is-loop-engineering)设计智能体的循环，[图工程](https://outcomeschool.com/blog/what-is-graph-engineering)则把系统设计成节点和边。
- **[工具调用](https://outcomeschool.com/blog/how-does-function-calling-work-in-llms)**让 LLM 可以请求我们的代码运行某个函数。**[MCP](https://outcomeschool.com/blog/what-is-mcp-model-context-protocol)**是将 AI 应用连接到工具和数据的通用标准。**[智能体技能](https://outcomeschool.com/blog/what-are-agent-skills)**通过渐进式披露把我们的专业知识交给智能体。
- **结构化输出**强制 LLM 返回符合 schema 的干净 JSON，因此输出可以安全地用于下一步。
- **[记忆](https://outcomeschool.com/blog/ai-agent-memory)**有四层：上下文窗口、短期记忆、长期记忆和外部知识。它有四个核心操作：写入、读取、更新、遗忘。
- **[多智能体系统](https://outcomeschool.com/blog/multi-agent-systems)**是多个职责聚焦的智能体协同工作，其基础是专业化、通信和协作。[子智能体](https://outcomeschool.com/blog/ai-subagents)让主上下文保持干净。**A2A**是跨供应商智能体通信的开放标准。
- **[多模态系统](https://outcomeschool.com/blog/multimodal-ai)**加入了图像、音频和视频。**[语音 AI](https://outcomeschool.com/blog/design-a-real-time-voice-ai-agent)**以流式方式运行 STT -> LLM -> TTS，延迟预算很紧，并且必须处理打断（barge-in）。**边缘 AI**在设备上运行小模型，通常采用[云边混合](https://outcomeschool.com/blog/cloud-vs-on-device-model-deployment)方式。
- **[护栏](https://outcomeschool.com/blog/how-do-llm-guardrails-work)**保护我们免于幻觉和不安全输出。防御**[提示词注入](https://outcomeschool.com/blog/prompt-injection-in-llms)**的手段包括最小权限、代码关卡、人工审批和双 LLM 模式。**AI 红队测试**在别人之前攻击我们自己的系统。**[LLM 水印](https://outcomeschool.com/blog/how-does-llm-watermarking-work)**在生成的文本中隐藏一个可检测的信号。
- **数据隐私与合规**通过 PII 脱敏、数据驻留、不训练条款、BAA（商业伙伴协议）和审计日志来满足 GDPR、HIPAA 和欧盟《AI 法案》的要求。
- AI 中的**可观测性**追踪 Token、成本、质量和工具调用。对于智能体，[追踪与跨度](https://outcomeschool.com/blog/ai-agent-observability)会展示每一步。
- **评估流水线**在 AI 中取代了单元测试。[LLM 评估](https://outcomeschool.com/blog/llm-evaluation)、[LLM 作为裁判](https://outcomeschool.com/blog/llm-as-a-judge)和[AI 智能体评估](https://outcomeschool.com/blog/ai-agent-evaluation)告诉我们改动是否带来了改进。
- **提示词管理**把提示词当作代码对待：版本化、测试，并逐步发布。
- **成本优化**是一项日常工作。使用更便宜的模型、提示词缓存、语义缓存、更短的输出、批量 API 和更好的检索。
- **多租户**需要按租户设置限制、配额、成本跟踪和数据隔离，尤其是在缓存中。
- **[微调](https://outcomeschool.com/blog/how-does-fine-tuning-work)**很少被需要。RAG 提供知识，微调提供行为。当我们确实需要微调时，[LoRA](https://outcomeschool.com/blog/lora-low-rank-adaptation-of-llms)是最流行的廉价方案。
- **[推理优化](https://outcomeschool.com/blog/llm-inference-optimization)**使用[量化](https://outcomeschool.com/blog/how-does-model-quantization-work)、[连续批处理](https://outcomeschool.com/blog/continuous-batching-in-llms)、[投机解码](https://outcomeschool.com/blog/speculative-decoding)、用于[推理模型](https://outcomeschool.com/blog/large-reasoning-models)的**测试时计算**、[Flash Attention](https://outcomeschool.com/blog/decoding-flash-attention)、[混合专家（MoE）](https://outcomeschool.com/blog/mixture-of-experts)、[模型蒸馏](https://outcomeschool.com/blog/how-does-knowledge-distillation-work)和[分组查询注意力（GQA）](https://outcomeschool.com/blog/grouped-query-attention)。
- AI 中的**容错**使用超时、重试、兜底模型、优雅降级和输出校验。
- **要解决任何 AI 系统设计问题**，都使用这 8 步方法：需求、AI 目标、数据准备、架构设计、模型选择与提示、评估、部署与服务、监控。

这就是从零设计真实 AI 系统所需的全部内容。

<a id="ai-system-design-key-concepts-glossary"></a>
