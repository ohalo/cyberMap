## 容错（Fault Tolerance）

AI 系统以许多新的方式失效：

- 模型 API 宕机（服务商故障）
- GPU 在生成过程中耗尽显存
- 模型返回意外格式（JSON 损坏）
- 向量数据库变慢
- 一个很长的智能体循环触发超时

要针对这些情况做设计。

<a id="timeouts"></a>
### 超时（Timeouts）

每一次 LLM 调用都要设置超时。如果耗时过长，就终止它，然后要么失败、要么重试。

<a id="retries-with-backoff"></a>
### 退避重试（Retries with Backoff）

对于瞬时错误（限流、5xx），使用指数退避进行重试。

<a id="fallback-models"></a>
### 兜底模型（Fallback Models）

如果主模型宕机，就自动切换到备用模型。比如主模型 = GPT-5.5，兜底模型 = Claude Opus 4.8。

<a id="graceful-degradation"></a>
### 优雅降级（Graceful Degradation）

如果 AI 功能失败，应用不应崩溃。它回退到更简单的体验："AI 当前不可用，请稍后重试。"

<a id="output-validation"></a>
### 输出校验（Output Validation）

在使用 LLM 输出之前，务必先校验它。如果我们要求的是 JSON 却得到了别的东西，就用更严格的提示词重试。

帮我们处理这些的工具：LiteLLM、LangChain、Helicone、Portkey。

在这里，我们构建容错的方式与构建任何其他系统时一样——超时、重试、兜底和优雅降级——但多了 AI 特有的变化：失败模式还包括 JSON 损坏、失控的智能体循环和服务商故障。现在，我们的 AI 系统即使失败也不会破坏用户体验。

<a id="how-to-solve-any-ai-system-design-problem"></a>
