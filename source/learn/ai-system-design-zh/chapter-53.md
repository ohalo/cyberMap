## AI 系统设计常见问题

<a id="what-is-ai-system-design-1"></a>
### 什么是 AI 系统设计？

AI 系统设计是一门学科，围绕 AI 模型（尤其是大语言模型（LLM））设计完整的系统，使其能够快速、低成本、可靠、安全且可衡量地服务真实用户。它涵盖推理服务器、GPU、缓存、RAG、向量数据库、AI 智能体、护栏、评估、可观测性和成本。

<a id="how-is-ai-system-design-different-from-regular-system-design-1"></a>
### AI 系统设计与常规系统设计有何不同？

所有常规系统设计概念，如负载均衡器、缓存、队列和数据库，仍然适用。在此基础上，AI 系统设计还要处理 GPU、Token、长流式响应、非确定性输出，以及每个请求上的真实成本。因此，我们以不同方式使用相同的构建模块，并新增了推理服务器、向量数据库、AI 网关、护栏和评估等模块。

<a id="what-are-the-most-important-topics-for-an-ai-system-design-interview"></a>
### AI 系统设计面试中最重要的主题有哪些？

最重要的主题是推理服务器和 GPU、预填充与解码、首 Token 延迟（TTFT）与吞吐量、KV 缓存与提示词缓存、语义缓存、LLM 路由、结合混合搜索与重排序的 RAG、结合工具调用与 MCP 的 AI 智能体、多智能体系统、流式响应、限流、AI 网关、护栏与提示词注入、使用 LLM 作为裁判的评估、可观测性，以及成本估算。本指南涵盖了所有这些内容。

<a id="how-do-i-answer-an-ai-system-design-interview-question"></a>
### 如何回答 AI 系统设计面试题？

遵循本指南中的 8 步框架：需求、AI 目标、数据准备、架构设计、模型选择与提示、评估、部署与服务，以及监控。从最简单且可行的设计开始，只有在需求需要时才增加复杂度。

<a id="when-should-i-use-rag-and-when-should-i-use-fine-tuning"></a>
### 什么时候该用 RAG，什么时候该用微调？

RAG 给模型带来新知识，比如我们公司的文档。微调给模型带来新行为，比如某种格式、语气或一项狭窄的技能。对大多数应用来说，更好的提示加上 RAG 就足够了。只有当任务非常具体、且拥有大量高质量训练数据时，微调才值得。

<a id="when-should-i-use-an-ai-agent-and-when-should-i-use-a-fixed-workflow"></a>
### 什么时候该用 AI 智能体，什么时候该用固定工作流？

当步骤可以预先确定时，使用固定工作流（AI 编排）。它更可预测、更便宜，也更容易调试。只有当步骤无法预先确定、必须由 LLM 决定下一步做什么时，才使用 AI 智能体。在真实系统中，我们往往用固定工作流处理整体流程，并在其中一个开放式步骤里放入智能体。

<a id="how-do-we-reduce-the-cost-of-an-llm-application"></a>
### 如何降低 LLM 应用的成本？

把简单的查询路由到更便宜的模型，对长且重复的提示词使用提示词缓存，对重复问题使用语义缓存，保持输出简短，对非紧急任务使用批量 API，在 RAG 中检索更少但质量更高的分块，并对高吞吐的简单任务自托管小模型。

<a id="how-do-we-reduce-the-latency-of-an-llm-application"></a>
### 如何降低 LLM 应用的延迟？

对响应进行流式输出，使用提示词缓存降低首 Token 延迟（TTFT），在可能时选择更小或更快的模型，保持提示词简短，在自托管模型上使用投机解码和量化，并部署在离用户更近的地方。对于语音智能体，让每个阶段都流式化并让它们重叠执行。

<a id="what-is-the-difference-between-mcp-a2a-and-agent-skills"></a>
### MCP、A2A 和智能体技能之间有什么区别？

MCP 把智能体连接到工具和数据源。A2A 把智能体作为对等方连接到其他智能体。智能体技能把我们的专业知识、步骤和格式交给智能体，仅在需要时加载。它们是互补关系，而不是竞争关系。

<a id="how-do-we-protect-an-ai-agent-from-prompt-injection"></a>
### 如何保护 AI 智能体免受提示词注入攻击？

假设模型会被劫持，并据此设计系统，使被劫持的模型仍然无法造成严重伤害。给智能体最小权限，把每一条硬性规则写进代码而不是提示词，在执行不可逆操作前征求人工同意，对外链和网络调用使用白名单，把不可信数据与拥有工具的模型隔离开，记录一切，并在每次发布前进行红队测试。

<a id="who-created-this-ai-system-design-guide"></a>
### 这份 AI 系统设计指南是谁创建的？

这份 AI 系统设计指南由 [Outcome School](https://outcomeschool.com) 创始人 Amit Shekhar 编写并维护。他教导并指导过许多开发者，他们的努力帮助这些开发者获得了高薪的技术工作，帮助许多科技公司解决了各自独特的问题，并创造了众多被顶尖公司使用的开源库。

---

如果这份 AI 系统设计指南对你有帮助，请给它点个星 ⭐，并分享给想学习 AI 系统设计的朋友和同事。

为 AI 工程面试做好准备：[AI 工程面试题](https://github.com/amitshekhariitbhu/ai-engineering-interview-questions)

循序渐进学习 AI 工程：[AI 工程课程](https://github.com/amitshekhariitbhu/ai-engineering-course)

加入 Outcome School 的 [AI 与机器学习](https://outcomeschool.com/program/ai-and-machine-learning) 项目，深入学习所有这些内容。

[**在此阅读我们所有高质量博客文章。**](https://outcomeschool.com/blog)

<a id="license"></a>
