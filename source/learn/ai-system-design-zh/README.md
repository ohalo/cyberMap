<p align="center">
    <img alt="AI 系统设计——学习如何一步步设计基于 LLM、RAG 和 AI 智能体构建的系统" src="./assets/banner.png">
</p>

<a id="ai-system-design"></a>
# AI 系统设计

> 本站为英文原版《AI System Design》的完整中文教程，共 54 章。使用左侧目录浏览，或用顶部搜索框查找关键词。

**AI 系统设计——一份完整指南，带你一步步学习 AI 系统设计：从 LLM 推理、GPU、KV 缓存、缓存机制，到 RAG、向量数据库、AI 智能体、MCP、多智能体系统、语音 AI、护栏、评估、可观测性、成本优化，以及一套助你攻克任何 AI 系统设计面试的分步框架。所有内容一网打尽，用通俗的语言讲清楚，每一次深入探究都配有详细博客。**

> 本 AI 系统设计指南适合任何想成为以下角色的人：
>
> - AI 工程师
> - 生成式 AI 工程师
> - LLM 工程师
> - 智能体式 AI 工程师
> - AI 智能体工程师
> - 前沿部署工程师
> - AI 解决方案架构师
> - AI 平台工程师
> - 应用 AI 工程师
> - 机器学习工程师
> - MLOps 工程师
> - LLMOps 工程师
> - 构建 AI 产品的后端工程师

---

<a id="prepared-and-maintained-by-the-founder-of-outcome-school-amit-shekhar"></a>
### 由 [Outcome School](https://outcomeschool.com) 的**创始人** Amit Shekhar 编写并维护

<a id="follow-amit-shekhar"></a>
### 关注 Amit Shekhar

- [X/Twitter](https://twitter.com/amitiitbhu)
- [LinkedIn](https://www.linkedin.com/in/amit-shekhar-iitbhu)
- [GitHub](https://github.com/amitshekhariitbhu)

<a id="follow-outcome-school"></a>
### 关注 Outcome School

- [YouTube](https://youtube.com/@OutcomeSchool)
- [X/Twitter](https://x.com/outcome_school)
- [LinkedIn](https://www.linkedin.com/company/outcomeschool)
- [GitHub](https://github.com/OutcomeSchool)

<a id="i-teach-at-outcome-school"></a>
## 我在 Outcome School 授课

- [AI 与机器学习](https://outcomeschool.com/program/ai-and-machine-learning)

---

> **注意：AI 系统设计发展非常迅速，因此随着我围绕新主题撰写更多博客，本指南也会持续扩充。收藏它，需要温习时随时回来看。保持学习。**

---

<a id="table-of-contents"></a>
## 目录

- [关于本 AI 系统设计指南](./chapter-01.md)
- [什么是 AI 系统设计？](./chapter-02.md)
- [本 AI 系统设计指南适合谁？](./chapter-03.md)
- [我们将在本 AI 系统设计指南中学到什么？](./chapter-04.md)
- [如何使用本 AI 系统设计指南](./chapter-05.md)
- [AI 系统设计学习路径](./chapter-06.md)
- [为什么要学习 AI 系统设计？](./chapter-07.md)
- [AI 系统设计与普通系统设计有何不同？](./chapter-08.md)
- [LLM 回顾](./chapter-09.md)
- [全局概览](./chapter-10.md)
- [推理服务器](./chapter-11.md)
  - [选择推理引擎](./chapter-11.md)
- [AI 硬件：GPU、TPU 与 LPU](./chapter-12.md)
- [Token、延迟与吞吐量](./chapter-13.md)
  - [首 Token 延迟（TTFT）](./chapter-13.md)
  - [每秒 Token 数（TPS）](./chapter-13.md)
  - [吞吐量](./chapter-13.md)
  - [单 Token 成本](./chapter-13.md)
- [预填充与解码：LLM 推理的两个阶段](./chapter-14.md)
  - [预填充（Prefill）](./chapter-14.md)
  - [解码（Decode）](./chapter-14.md)
  - [分块预填充](./chapter-14.md)
  - [预填充-解码分离](./chapter-14.md)
- [扩展 AI 系统](./chapter-15.md)
  - [纵向扩展](./chapter-15.md)
  - [横向扩展](./chapter-15.md)
  - [张量并行](./chapter-15.md)
  - [流水线并行](./chapter-15.md)
  - [如何选择](./chapter-15.md)
- [面向 AI 的自动扩缩容](./chapter-16.md)
- [面向 AI 的粗略估算](./chapter-17.md)
  - [Token 估算](./chapter-17.md)
  - [GPU 估算](./chapter-17.md)
  - [成本估算](./chapter-17.md)
- [LLM 服务器的负载均衡](./chapter-18.md)
  - [最少未完成 Token 优先](./chapter-18.md)
  - [前缀感知路由](./chapter-18.md)
  - [粘性会话](./chapter-18.md)
- [AI 中的缓存](./chapter-19.md)
  - [KV 缓存](./chapter-19.md)
  - [KV 缓存压缩](./chapter-19.md)
  - [提示词缓存](./chapter-19.md)
  - [语义缓存](./chapter-19.md)
  - [嵌入缓存](./chapter-19.md)
- [LLM 路由（模型路由）](./chapter-20.md)
- [向量数据库](./chapter-21.md)
  - [向量索引类型](./chapter-21.md)
- [RAG（检索增强生成）](./chapter-22.md)
  - [文档解析与摄取](./chapter-22.md)
  - [分块策略](./chapter-22.md)
  - [混合搜索](./chapter-22.md)
  - [使用 HyDE 进行查询改写](./chapter-22.md)
  - [重排序](./chapter-22.md)
  - [ColBERT 与后期交互](./chapter-22.md)
  - [智能体式 RAG](./chapter-22.md)
  - [GraphRAG](./chapter-22.md)
  - [无向量 RAG](./chapter-22.md)
- [上下文窗口管理](./chapter-23.md)
  - [上下文腐化、中间信息丢失与 RoPE 衰减](./chapter-23.md)
  - [上下文工程](./chapter-23.md)
  - [截断](./chapter-23.md)
  - [摘要](./chapter-23.md)
  - [滑动窗口](./chapter-23.md)
  - [压缩整理](./chapter-23.md)
  - [分层记忆](./chapter-23.md)
- [流式响应](./chapter-24.md)
  - [SSE（服务器发送事件）](./chapter-24.md)
  - [WebSockets](./chapter-24.md)
- [面向长时 AI 任务的异步处理](./chapter-25.md)
- [AI 系统中的消息队列](./chapter-26.md)
- [AI 中的限流](./chapter-27.md)
  - [每分钟 Token 数（TPM）](./chapter-27.md)
  - [每分钟请求数（RPM）](./chapter-27.md)
  - [并发请求](./chapter-27.md)
  - [基于成本的限流](./chapter-27.md)
- [AI 网关](./chapter-28.md)
- [嵌入流水线](./chapter-29.md)
  - [选择嵌入模型](./chapter-29.md)
  - [套娃嵌入（Matryoshka Embeddings）](./chapter-29.md)
- [AI 智能体与智能体系统](./chapter-30.md)
  - [五个核心组成部分](./chapter-30.md)
  - [AI 智能体端到端工作流程](./chapter-30.md)
  - [AI 智能体的类型](./chapter-30.md)
  - [计算机操作智能体与浏览器智能体](./chapter-30.md)
  - [常见失败模式](./chapter-30.md)
  - [AI 编排与 AI 智能体的区别](./chapter-30.md)
  - [循环工程](./chapter-30.md)
  - [图工程](./chapter-30.md)
- [工具调用](./chapter-31.md)
- [MCP（模型上下文协议）](./chapter-32.md)
  - [MCP 的工作原理](./chapter-32.md)
  - [为什么 MCP 对 AI 系统设计很重要](./chapter-32.md)
  - [何时使用 MCP](./chapter-32.md)
  - [何时没必要使用 MCP](./chapter-32.md)
- [智能体技能](./chapter-33.md)
- [结构化输出](./chapter-34.md)
- [AI 智能体的记忆](./chapter-35.md)
  - [记忆栈](./chapter-35.md)
  - [四项核心操作](./chapter-35.md)
  - [运行时记忆如何流转](./chapter-35.md)
  - [该存什么、不该存什么](./chapter-35.md)
- [多智能体系统](./chapter-36.md)
  - [三大支柱](./chapter-36.md)
  - [常见智能体角色](./chapter-36.md)
  - [具体示例：客户支持](./chapter-36.md)
  - [协作模式](./chapter-36.md)
  - [AI 子智能体](./chapter-36.md)
  - [权衡取舍](./chapter-36.md)
  - [A2A（Agent2Agent 协议）](./chapter-36.md)
  - [A2A 的工作原理](./chapter-36.md)
  - [MCP 与 A2A 如何配合](./chapter-36.md)
- [多模态系统](./chapter-37.md)
  - [存储](./chapter-37.md)
  - [预处理流水线](./chapter-37.md)
  - [Token 成本](./chapter-37.md)
  - [输出模态](./chapter-37.md)
  - [延迟](./chapter-37.md)
  - [语音与实时 API](./chapter-37.md)
  - [边缘 AI 与端侧推理](./chapter-37.md)
- [护栏与安全](./chapter-38.md)
  - [输入护栏](./chapter-38.md)
  - [输出护栏](./chapter-38.md)
  - [提示词注入](./chapter-38.md)
  - [AI 红队测试](./chapter-38.md)
  - [LLM 水印](./chapter-38.md)
- [数据隐私与合规](./chapter-39.md)
  - [PII 脱敏](./chapter-39.md)
  - [数据驻留](./chapter-39.md)
  - [不训练条款与 BAA 条款](./chapter-39.md)
  - [语音与多模态隐私](./chapter-39.md)
  - [审计日志](./chapter-39.md)
- [AI 系统中的可观测性](./chapter-40.md)
- [评估流水线](./chapter-41.md)
  - [LLM 作为裁判](./chapter-41.md)
  - [评估 AI 智能体](./chapter-41.md)
- [提示词管理](./chapter-42.md)
  - [使用 DSPy 进行程序化提示](./chapter-42.md)
- [成本优化](./chapter-43.md)
  - [1. 尽可能使用更便宜的模型](./chapter-43.md)
  - [2. 使用提示词缓存](./chapter-43.md)
  - [3. 使用语义缓存](./chapter-43.md)
  - [4. 缩短输出](./chapter-43.md)
  - [5. 自托管更小的模型](./chapter-43.md)
  - [6. 批量推理](./chapter-43.md)
  - [7. 更好的检索（针对 RAG）](./chapter-43.md)
- [多租户](./chapter-44.md)
- [微调基础设施](./chapter-45.md)
  - [训练集群](./chapter-45.md)
  - [训练数据流水线](./chapter-45.md)
  - [实验跟踪](./chapter-45.md)
  - [模型注册表](./chapter-45.md)
  - [评估](./chapter-45.md)
- [推理优化](./chapter-46.md)
  - [量化](./chapter-46.md)
  - [连续批处理](./chapter-46.md)
  - [投机解码](./chapter-46.md)
  - [测试时计算（推理时扩展）](./chapter-46.md)
  - [Flash Attention](./chapter-46.md)
  - [混合专家（MoE）](./chapter-46.md)
  - [模型蒸馏](./chapter-46.md)
  - [分组查询注意力（GQA）](./chapter-46.md)
- [容错](./chapter-47.md)
  - [超时](./chapter-47.md)
  - [退避重试](./chapter-47.md)
  - [兜底模型](./chapter-47.md)
  - [优雅降级](./chapter-47.md)
  - [输出校验](./chapter-47.md)
- [如何解决任意 AI 系统设计问题](./chapter-48.md)
  - [第 1 步：需求](./chapter-48.md)
  - [第 2 步：AI 目标](./chapter-48.md)
  - [第 3 步：数据准备](./chapter-48.md)
  - [第 4 步：架构设计](./chapter-48.md)
  - [第 5 步：模型选择与提示](./chapter-48.md)
  - [第 6 步：评估](./chapter-48.md)
  - [第 7 步：部署与上线服务](./chapter-48.md)
  - [第 8 步：监控](./chapter-48.md)
- [真实世界 AI 系统案例研究](./chapter-49.md)
  - [案例研究 1：Claude Code 的工作原理](./chapter-49.md)
  - [案例研究 2：Cursor 的工作原理](./chapter-49.md)
  - [案例研究 3：设计实时语音 AI 智能体](./chapter-49.md)
- [AI 系统设计面试题](./chapter-50.md)
- [快速总结](./chapter-51.md)
- [AI 系统设计核心概念术语表](./chapter-52.md)
- [AI 系统设计常见问题](./chapter-53.md)
- [许可证](./chapter-54.md)

<a id="about-this-ai-system-design-guide"></a>
