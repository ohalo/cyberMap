## AI 的粗略估算

在 AI 系统设计面试中，我们估算三件事：

1. Token 估算
2. GPU 估算
3. 存储估算（针对向量数据库、嵌入、日志）

举个例子。我们正在构建一个类似 ChatGPT 的产品。假设我们有 1000 万日活跃用户，每个用户每天进行 5 次对话，每次对话平均有 2000 个输入 Token 和 500 个输出 Token。

<a id="token-estimation"></a>
### Token 估算

```
Daily input tokens  = 10 million * 5 * 2000 = 100 billion tokens per day
Daily output tokens = 10 million * 5 * 500  = 25  billion tokens per day
Total tokens per day = 125 billion tokens
```

<a id="gpu-estimation"></a>
### GPU 估算

假设一张 H100 GPU 在 Llama-70B 级别的模型上每秒可以生成 5000 个 Token。

```
Tokens per H100 per day = 5000 * 60 * 60 * 24 = 432 million tokens per day
Total H100 GPUs needed  = 25 billion / 432 million = ~58 GPUs (just for output)
```

对于输入处理，我们通常需要更少的 GPU，因为输入 Token 是并行处理的（我们会在连续批处理中看到这一点）。

所以大致需要 60 到 100 张 H100 GPU。

<a id="cost-estimation"></a>
### 成本估算

```
H100 cost per hour = $3 (rented)
Daily cost  = 60 * 24 * 3 = $4320 per day
Monthly cost = ~$130,000 per month
```

这只是推理本身的成本。存储、向量数据库、可观测性等还会增加更多成本。

这类估算正是我们在 AI 系统设计面试中要做的。这里的数字只是示例，但方法才是关键。

<a id="load-balancing-for-llm-servers"></a>
