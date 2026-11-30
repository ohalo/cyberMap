## 流式响应

在普通 API 中，服务器在工作完成后发送一次响应。

在 AI 中，我们不能等待完整响应。一个长回答可能要花 30 秒。用户无法盯着空白屏幕看 30 秒。

所以我们对响应做**流式**处理。LLM 一生成 Token，我们就把它发给用户。用户看着文字逐字出现。这被称为 [**Token 流式传输**](https://outcomeschool.com/blog/how-does-token-streaming-work)。

普通响应与流式响应的区别如下所示：

```
Regular HTTP (no streaming)

   Client                       Server
     |                            |
     | --- request -------------> |
     |                            |  (model generates 500 tokens)
     |                            |  ...
     |                            |  ~10 seconds later
     | <-- full response -------- |
     |     (all 500 tokens)       |


Streaming (SSE)

   Client                       Server
     |                            |
     | --- request -------------> |
     | <-- "Once" --------------- |  ~800 ms (TTFT)
     | <-- " upon" -------------- |
     | <-- " a" ----------------- |
     | <-- " time" -------------- |
     |        ...                 |
     | <-- " end" --------------- |  ~10 seconds total
     | <-- [DONE] --------------- |
     |                            |
```

在流式传输中，用户在 TTFT（不到一秒）时看到第一个 Token，并看着响应逐渐构建起来。在普通 HTTP 响应中，用户盯着空白屏幕 10 秒，然后所有内容一次性出现。流式传输正是让慢速 LLM 感觉很快的原因。它效果完美。

流式传输主要有两种方式。我们有一篇单独的详细博客讲 [HTTP 请求、长轮询、WebSocket 与 SSE](https://outcomeschool.com/blog/http-request-long-polling-websocket-sse)，对这些方式做了深入解释。

<a id="server-sent-events-sse"></a>
### 服务器发送事件（SSE）

最流行的方式。客户端打开一个 HTTP 连接。服务器保持连接打开，并在数据块到来时写入。每个数据块都是一条以 `data:` 开头的小消息，流以特殊的 `[DONE]` 标记结束。这就是 ChatGPT 网页版所使用的。

<a id="websockets"></a>
### WebSockets

一种双向流式连接。当我们还需要在流进行中接收来自客户端的消息时使用（比如取消请求或发送更多上下文）。

流式传输改变了我们后端的很多东西：

- 连接必须长时间保持存活（有时是几分钟）。
- 我们不能使用 30 秒就超时的普通负载均衡器。需要配置长超时。
- 我们需要优雅地处理断连（用户关闭了标签页）。

<a id="async-processing-for-long-ai-tasks"></a>
